import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/config/app_config.dart';
import '../core/network/dio_client.dart';
import '../models/billing_model.dart';
import '../models/chat_message.dart';
import '../models/daily_insight_model.dart';
import '../models/kundli_model.dart';
import '../models/panchang_model.dart';
import '../models/user_profile.dart';
import '../models/voice_chat_model.dart';
import '../services/astrology_api_service.dart';
import '../services/auth_service.dart';
import '../services/nominatim_service.dart';
import '../services/voice_services.dart';

const _kSessionStorageKey = 'vedic_jyotish_session_v1';
const _kThemeModeStorageKey = 'vedic_jyotish_theme_mode_v1';

final sharedPreferencesProvider = Provider<SharedPreferences>((ref) {
  throw UnimplementedError('sharedPreferencesProvider must be overridden in main()');
});

final themeModeProvider = StateNotifierProvider<ThemeModeNotifier, ThemeMode>((ref) {
  final prefs = ref.watch(sharedPreferencesProvider);
  return ThemeModeNotifier(prefs);
});

class ThemeModeNotifier extends StateNotifier<ThemeMode> {
  ThemeModeNotifier(this._prefs) : super(_loadInitial(_prefs));

  final SharedPreferences _prefs;

  static ThemeMode _loadInitial(SharedPreferences prefs) {
    final raw = prefs.getString(_kThemeModeStorageKey);
    if (raw == 'dark') return ThemeMode.dark;
    if (raw == 'light') return ThemeMode.light;
    return ThemeMode.light;
  }

  Future<void> toggle() async {
    final next = state == ThemeMode.dark ? ThemeMode.light : ThemeMode.dark;
    state = next;
    await _prefs.setString(_kThemeModeStorageKey, next == ThemeMode.dark ? 'dark' : 'light');
  }
}

final sessionProvider = StateNotifierProvider<SessionNotifier, UserSession?>((ref) {
  final prefs = ref.watch(sharedPreferencesProvider);
  return SessionNotifier(prefs);
});

class SessionNotifier extends StateNotifier<UserSession?> {
  SessionNotifier(this._prefs) : super(_loadInitial(_prefs));

  final SharedPreferences _prefs;

  static UserSession? _loadInitial(SharedPreferences prefs) {
    final raw = prefs.getString(_kSessionStorageKey);
    if (raw == null || raw.isEmpty) return null;
    try {
      final decoded = jsonDecode(raw) as Map<String, dynamic>;
      return UserSession.fromJson(decoded);
    } catch (_) {
      return null;
    }
  }

  Future<void> saveSession(UserSession session) async {
    state = session;
    await _prefs.setString(_kSessionStorageKey, jsonEncode(session.toJson()));
  }

  Future<void> logout() async {
    state = null;
    await _prefs.remove(_kSessionStorageKey);
  }
}

final authServiceProvider = Provider<AuthService>((ref) => AuthService());
final nominatimServiceProvider = Provider<NominatimService>((ref) => NominatimService());

final voiceRecorderServiceProvider = Provider<VoiceRecorderService>((ref) {
  final svc = RecordVoiceRecorderService();
  ref.onDispose(svc.dispose);
  return svc;
});

final voicePlayerServiceProvider = Provider<VoicePlayerService>((ref) {
  final svc = AudioPlayersVoicePlayerService();
  ref.onDispose(svc.dispose);
  return svc;
});

final dioProvider = Provider<Dio>((ref) {
  final session = ref.watch(sessionProvider);
  return createDioClient(
    baseUrl: session?.apiBaseUrl ?? AppConfig.defaultApiBaseUrl,
    jwtToken: session?.jwtToken,
  );
});

final astrologyApiServiceProvider = Provider<AstrologyApiService>((ref) {
  return AstrologyApiService(dio: ref.watch(dioProvider));
});

/// Independent Input ("Speak in") and Output ("Reply in") language selections.
final inputLanguageProvider = StateProvider<String>((ref) => 'auto');
final outputLanguageProvider = StateProvider<String>((ref) => 'en-US');
final autoSpeakRepliesProvider = StateProvider<bool>((ref) => true);

/// Active BottomNavigation tab index (0 = AI Chat, 1 = Daily Home, 2 = My Kundli & Remedies).
final activeTabIndexProvider = StateProvider<int>((ref) => 0);

/// Chart style toggle on Tab 3 (true = North Indian Diamond, false = South Indian Grid).
final isNorthIndianChartProvider = StateProvider<bool>((ref) => true);

/// Talking Avatar real-time lip-sync & playback state.
class AvatarSpeechState {
  const AvatarSpeechState({
    this.isSpeaking = false,
    this.isRecording = false,
    this.isTranscribing = false,
    this.mouthShape = 'rest',
    this.amplitude = 0.0,
    this.activeMessageId,
    this.speakingLanguage,
  });

  final bool isSpeaking;
  final bool isRecording;
  final bool isTranscribing;
  final String mouthShape;
  final double amplitude; // 0.0 to 1.0
  final String? activeMessageId;
  final String? speakingLanguage;

  AvatarSpeechState copyWith({
    bool? isSpeaking,
    bool? isRecording,
    bool? isTranscribing,
    String? mouthShape,
    double? amplitude,
    String? activeMessageId,
    String? speakingLanguage,
    bool clearActive = false,
  }) {
    return AvatarSpeechState(
      isSpeaking: isSpeaking ?? this.isSpeaking,
      isRecording: isRecording ?? this.isRecording,
      isTranscribing: isTranscribing ?? this.isTranscribing,
      mouthShape: mouthShape ?? this.mouthShape,
      amplitude: amplitude ?? this.amplitude,
      activeMessageId: clearActive ? null : (activeMessageId ?? this.activeMessageId),
      speakingLanguage: clearActive ? null : (speakingLanguage ?? this.speakingLanguage),
    );
  }
}

final avatarSpeechProvider =
    StateNotifierProvider<AvatarSpeechNotifier, AvatarSpeechState>((ref) {
  return AvatarSpeechNotifier(ref.watch(voicePlayerServiceProvider));
});

class AvatarSpeechNotifier extends StateNotifier<AvatarSpeechState> {
  AvatarSpeechNotifier(this._player) : super(const AvatarSpeechState()) {
    _posSub = _player.positionStream.listen(_onPlaybackPosition);
    _completeSub = _player.completeStream.listen((_) => _finishSpeaking());
  }

  final VoicePlayerService _player;
  StreamSubscription<Duration>? _posSub;
  StreamSubscription<void>? _completeSub;
  Timer? _fallbackTimer;
  List<VisemeCue> _activeVisemes = const [];
  int _fallbackTick = 0;

  void setRecording(bool recording) {
    state = state.copyWith(isRecording: recording);
  }

  void setTranscribing(bool transcribing) {
    state = state.copyWith(isTranscribing: transcribing);
  }

  Future<void> speak({
    required String messageId,
    required String audioBase64,
    String mimeType = 'audio/mpeg',
    List<VisemeCue> visemes = const [],
    String? languageLabel,
  }) async {
    await stopSpeaking();
    final bytes = base64Decode(audioBase64);
    _activeVisemes = List<VisemeCue>.from(visemes)
      ..sort((a, b) => a.offsetMs.compareTo(b.offsetMs));

    state = state.copyWith(
      isSpeaking: true,
      mouthShape: _activeVisemes.isNotEmpty ? _activeVisemes.first.mouthShape : 'open_aa',
      amplitude: 0.45,
      activeMessageId: messageId,
      speakingLanguage: languageLabel,
    );

    if (_activeVisemes.isEmpty) {
      // Fallback to rhythmic audio-amplitude lip movement when visemes are unavailable.
      _startAmplitudeFallback();
    }

    await _player.playBytes(bytes, mimeType: mimeType);
  }

  void _onPlaybackPosition(Duration position) {
    if (!state.isSpeaking || _activeVisemes.isEmpty) return;
    final posMs = position.inMilliseconds;

    VisemeCue? active;
    for (final cue in _activeVisemes) {
      if (cue.offsetMs <= posMs) {
        active = cue;
      } else {
        break;
      }
    }

    if (active != null) {
      final amp = switch (active.mouthShape) {
        'rest' || 'closed_mbp' => 0.05,
        'fv' || 'th' => 0.35,
        'wide_ee' || 'neutral' => 0.55,
        'round_oo' => 0.72,
        'open_aa' => 0.95,
        _ => 0.4,
      };
      if (state.mouthShape != active.mouthShape || (state.amplitude - amp).abs() > 0.05) {
        state = state.copyWith(mouthShape: active.mouthShape, amplitude: amp);
      }
    }
  }

  void _startAmplitudeFallback() {
    _fallbackTimer?.cancel();
    _fallbackTick = 0;
    const shapes = ['open_aa', 'wide_ee', 'round_oo', 'closed_mbp', 'open_aa', 'th'];
    _fallbackTimer = Timer.periodic(const Duration(milliseconds: 110), (_) {
      if (!state.isSpeaking) {
        _fallbackTimer?.cancel();
        return;
      }
      _fallbackTick++;
      final shape = shapes[_fallbackTick % shapes.length];
      final amp = 0.35 + 0.55 * (0.5 + 0.5 * math.sin(_fallbackTick * 0.9));
      state = state.copyWith(mouthShape: shape, amplitude: amp);
    });
  }

  void _finishSpeaking() {
    _fallbackTimer?.cancel();
    _activeVisemes = const [];
    state = state.copyWith(
      isSpeaking: false,
      mouthShape: 'rest',
      amplitude: 0.0,
      clearActive: true,
    );
  }

  Future<void> stopSpeaking() async {
    _fallbackTimer?.cancel();
    _activeVisemes = const [];
    await _player.stop();
    state = state.copyWith(
      isSpeaking: false,
      mouthShape: 'rest',
      amplitude: 0.0,
      clearActive: true,
    );
  }

  @override
  void dispose() {
    _posSub?.cancel();
    _completeSub?.cancel();
    _fallbackTimer?.cancel();
    super.dispose();
  }
}

/// Kundli state provider (loads/caches from /api/kundli).
final kundliProvider = FutureProvider<KundliModel?>((ref) async {
  final session = ref.watch(sessionProvider);
  if (session == null || !session.isOnboarded) return null;
  final api = ref.watch(astrologyApiServiceProvider);
  return api.fetchKundli(birthDetails: session.birthDetails!);
});

/// Daily Panchang provider (/api/panchang).
final panchangProvider = FutureProvider<PanchangModel?>((ref) async {
  final session = ref.watch(sessionProvider);
  if (session == null || !session.isOnboarded) return null;
  final api = ref.watch(astrologyApiServiceProvider);
  return api.fetchPanchang(birthDetails: session.birthDetails!);
});

/// Daily AI Insight provider (/api/daily-insight).
final dailyInsightLanguageProvider = StateProvider<String>((ref) => 'English');

final dailyInsightProvider = FutureProvider<DailyInsightModel?>((ref) async {
  final session = ref.watch(sessionProvider);
  if (session == null || !session.isOnboarded) return null;
  final lang = ref.watch(dailyInsightLanguageProvider);
  final api = ref.watch(astrologyApiServiceProvider);
  return api.fetchDailyInsight(birthDetails: session.birthDetails!, language: lang);
});

/// Transparent Billing Status & Plans providers.
final billingStatusProvider = FutureProvider<BillingStatus?>((ref) async {
  final session = ref.watch(sessionProvider);
  if (session == null || !session.isOnboarded) return null;
  final api = ref.watch(astrologyApiServiceProvider);
  return api.fetchBillingStatus();
});

final billingPlansProvider = FutureProvider<List<BillingPlan>>((ref) async {
  final api = ref.watch(astrologyApiServiceProvider);
  return api.fetchBillingPlans();
});

/// Remedies checklist state notifier.
final remediesProvider =
    StateNotifierProvider<RemediesNotifier, AsyncValue<List<RemedyItem>>>((ref) {
  final api = ref.watch(astrologyApiServiceProvider);
  final session = ref.watch(sessionProvider);
  return RemediesNotifier(api, enabled: session?.isOnboarded ?? false);
});

class RemediesNotifier extends StateNotifier<AsyncValue<List<RemedyItem>>> {
  RemediesNotifier(this._api, {required bool enabled})
      : super(enabled ? const AsyncValue.loading() : const AsyncValue.data([])) {
    if (enabled) {
      refresh();
    }
  }

  final AstrologyApiService _api;

  Future<void> refresh() async {
    try {
      final items = await _api.fetchRemedies();
      state = AsyncValue.data(items);
    } catch (e, st) {
      state = AsyncValue.error(e, st);
    }
  }

  void mergeNewRemedies(List<RemedyItem> newItems) {
    if (newItems.isEmpty) return;
    final current = state.valueOrNull ?? const <RemedyItem>[];
    final existingIds = current.map((e) => e.id).toSet();
    final uniqueNew = newItems.where((r) => !existingIds.contains(r.id)).toList();
    if (uniqueNew.isNotEmpty) {
      state = AsyncValue.data([...uniqueNew, ...current]);
    }
  }

  Future<void> toggleCompleted(RemedyItem item) async {
    final current = state.valueOrNull ?? const <RemedyItem>[];
    final targetStatus = !item.isCompleted;
    state = AsyncValue.data([
      for (final r in current)
        if (r.id == item.id) r.copyWith(isCompleted: targetStatus) else r,
    ]);
    try {
      final updated = await _api.toggleRemedy(
        remedyId: item.id,
        isCompleted: targetStatus,
      );
      state = AsyncValue.data([
        for (final r in current)
          if (r.id == updated.id) updated else r,
      ]);
    } catch (_) {
      state = AsyncValue.data(current);
    }
  }
}

/// Chat state + SSE streaming + Voice Chat controller.
class ChatState {
  const ChatState({
    this.messages = const [],
    this.isLoadingHistory = false,
    this.isStreaming = false,
    this.needsUpgrade = false,
    this.errorMessage,
  });

  final List<ChatMessageModel> messages;
  final bool isLoadingHistory;
  final bool isStreaming;
  final bool needsUpgrade;
  final String? errorMessage;

  ChatState copyWith({
    List<ChatMessageModel>? messages,
    bool? isLoadingHistory,
    bool? isStreaming,
    bool? needsUpgrade,
    String? errorMessage,
    bool clearError = false,
  }) {
    return ChatState(
      messages: messages ?? this.messages,
      isLoadingHistory: isLoadingHistory ?? this.isLoadingHistory,
      isStreaming: isStreaming ?? this.isStreaming,
      needsUpgrade: needsUpgrade ?? this.needsUpgrade,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

final chatProvider = StateNotifierProvider<ChatNotifier, ChatState>((ref) {
  return ChatNotifier(ref);
});

class ChatNotifier extends StateNotifier<ChatState> {
  ChatNotifier(this._ref) : super(const ChatState()) {
    final session = _ref.read(sessionProvider);
    if (session != null && session.isOnboarded) {
      loadHistory();
    }
  }

  final Ref _ref;
  CancelToken? _activeCancelToken;

  Future<void> loadHistory() async {
    final session = _ref.read(sessionProvider);
    if (session == null || !session.isOnboarded) return;
    state = state.copyWith(isLoadingHistory: true, clearError: true);
    try {
      final api = _ref.read(astrologyApiServiceProvider);
      final history = await api.fetchChatHistory(limit: 20);
      state = state.copyWith(messages: history, isLoadingHistory: false);
    } catch (e) {
      state = state.copyWith(
        isLoadingHistory: false,
        errorMessage: 'Could not load chat history: $e',
      );
    }
  }

  Future<void> sendMessage(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty || state.isStreaming) return;
    final session = _ref.read(sessionProvider);
    if (session == null || !session.isOnboarded) return;

    final inLang = _ref.read(inputLanguageProvider);
    final outLang = _ref.read(outputLanguageProvider);
    final includeTts = _ref.read(autoSpeakRepliesProvider);

    final userMsg = ChatMessageModel(
      id: 'local_u_${DateTime.now().microsecondsSinceEpoch}',
      role: 'user',
      content: trimmed,
    );
    final aiMsgId = 'local_a_${DateTime.now().microsecondsSinceEpoch}';
    final aiPlaceholder = ChatMessageModel(
      id: aiMsgId,
      role: 'assistant',
      content: '',
      isStreaming: true,
    );

    state = state.copyWith(
      messages: [...state.messages, userMsg, aiPlaceholder],
      isStreaming: true,
      clearError: true,
    );

    _activeCancelToken = CancelToken();
    final api = _ref.read(astrologyApiServiceProvider);
    final buffer = StringBuffer();
    List<RemedyItem> extractedRemedies = const [];
    String? audioBase64;
    String? audioMimeType;
    List<VisemeCue> visemes = const [];

    try {
      final stream = api.streamChat(
        userId: session.userId,
        message: trimmed,
        birthDetails: session.birthDetails,
        inputLanguage: inLang,
        outputLanguage: outLang,
        includeTts: includeTts,
        cancelToken: _activeCancelToken,
      );

      await for (final event in stream) {
        if (event.event == 'delta') {
          final chunk = event.data['text'] as String? ?? '';
          buffer.write(chunk);
          _updateAssistantBubble(aiMsgId, buffer.toString(), isStreaming: true);
        } else if (event.event == 'error') {
          final err = event.data['detail'] as String? ?? 'Unknown streaming error';
          throw Exception(err);
        } else if (event.event == 'done') {
          final fullText = event.data['full_text'] as String?;
          if (fullText != null && fullText.isNotEmpty) {
            buffer
              ..clear()
              ..write(fullText);
          }
          final rawRemedies = event.data['saved_remedies'] as List? ?? const [];
          extractedRemedies = rawRemedies
              .whereType<Map>()
              .map((r) => RemedyItem.fromJson(Map<String, dynamic>.from(r)))
              .toList();
          audioBase64 = event.data['audio_base64'] as String?;
          audioMimeType = event.data['audio_mime_type'] as String?;
          final rawVisemes = event.data['visemes'] as List? ?? const [];
          visemes = rawVisemes
              .whereType<Map>()
              .map((v) => VisemeCue.fromJson(Map<String, dynamic>.from(v)))
              .toList();
        }
      }

      _updateAssistantBubble(
        aiMsgId,
        buffer.isEmpty ? 'Namaste! Please ask again in a moment.' : buffer.toString(),
        isStreaming: false,
        savedRemedies: extractedRemedies,
        audioBase64: audioBase64,
        audioMimeType: audioMimeType,
        visemes: visemes,
      );
      if (extractedRemedies.isNotEmpty) {
        _ref.read(remediesProvider.notifier).mergeNewRemedies(extractedRemedies);
      }
      _ref.invalidate(billingStatusProvider);
      state = state.copyWith(isStreaming: false, needsUpgrade: false);

      if (includeTts && audioBase64 != null && audioBase64.isNotEmpty) {
        await _ref.read(avatarSpeechProvider.notifier).speak(
              messageId: aiMsgId,
              audioBase64: audioBase64,
              mimeType: audioMimeType ?? 'audio/mpeg',
              visemes: visemes,
              languageLabel: outLang,
            );
      }
    } catch (e) {
      final is402 = e is DioException && e.response?.statusCode == 402;
      _updateAssistantBubble(
        aiMsgId,
        buffer.isEmpty
            ? (is402
                ? 'Your 5 free credits have been used. Tap "Plans" to unlock a one-time pack or 30-day pass.'
                : 'Unable to connect right now. Please check your server URL or API token.')
            : buffer.toString(),
        isStreaming: false,
      );
      state = state.copyWith(
        isStreaming: false,
        needsUpgrade: is402,
        errorMessage: is402 ? 'Free credits exhausted.' : e.toString(),
      );
    } finally {
      _activeCancelToken = null;
    }
  }

  /// Start or stop microphone recording and submit audio to /api/voice-chat.
  Future<void> toggleVoiceRecording() async {
    final session = _ref.read(sessionProvider);
    if (session == null || !session.isOnboarded || state.isStreaming) return;

    final recorder = _ref.read(voiceRecorderServiceProvider);
    final avatarNotifier = _ref.read(avatarSpeechProvider.notifier);
    final avatarState = _ref.read(avatarSpeechProvider);

    if (!avatarState.isRecording) {
      final permitted = await recorder.hasPermission();
      if (!permitted) {
        state = state.copyWith(errorMessage: 'Microphone permission is required for voice chat.');
        return;
      }
      await avatarNotifier.stopSpeaking();
      await recorder.startRecording();
      avatarNotifier.setRecording(true);
      return;
    }

    // Stop recording and send audio clip to /api/voice-chat
    avatarNotifier.setRecording(false);
    final clip = await recorder.stopRecording();
    if (clip == null || clip.bytes.isEmpty) {
      state = state.copyWith(errorMessage: 'No audio was captured. Please try speaking again.');
      return;
    }

    final inLang = _ref.read(inputLanguageProvider);
    final outLang = _ref.read(outputLanguageProvider);
    final userMsgId = 'voice_u_${DateTime.now().microsecondsSinceEpoch}';
    final aiMsgId = 'voice_a_${DateTime.now().microsecondsSinceEpoch}';

    avatarNotifier.setTranscribing(true);
    state = state.copyWith(
      isStreaming: true,
      clearError: true,
      messages: [
        ...state.messages,
        ChatMessageModel(
          id: userMsgId,
          role: 'user',
          content: 'Transcribing your voice...',
          isVoice: true,
          isStreaming: true,
        ),
        ChatMessageModel(
          id: aiMsgId,
          role: 'assistant',
          content: '',
          isStreaming: true,
        ),
      ],
    );

    try {
      final api = _ref.read(astrologyApiServiceProvider);
      final result = await api.sendVoiceChat(
        userId: session.userId,
        inputLanguage: inLang,
        outputLanguage: outLang,
        audioBytes: clip.bytes,
        audioMimeType: clip.mimeType,
        filename: clip.filename,
        birthDetails: session.birthDetails,
        includeTts: true,
      );

      avatarNotifier.setTranscribing(false);
      state = state.copyWith(
        isStreaming: false,
        messages: [
          for (final m in state.messages)
            if (m.id == userMsgId)
              m.copyWith(
                content: result.userTranscript,
                isStreaming: false,
                detectedLanguage: result.detectedInputLanguage,
              )
            else if (m.id == aiMsgId)
              m.copyWith(
                content: result.reply,
                isStreaming: false,
                detectedLanguage: result.outputLanguage,
                savedRemedies: result.savedRemedies,
                audioBase64: result.audioBase64,
                audioMimeType: result.audioMimeType,
                visemes: result.visemes,
              )
            else
              m,
        ],
      );

      if (result.savedRemedies.isNotEmpty) {
        _ref.read(remediesProvider.notifier).mergeNewRemedies(result.savedRemedies);
      }
      _ref.invalidate(billingStatusProvider);

      if (result.audioBase64 != null && result.audioBase64!.isNotEmpty) {
        await avatarNotifier.speak(
          messageId: aiMsgId,
          audioBase64: result.audioBase64!,
          mimeType: result.audioMimeType ?? 'audio/mpeg',
          visemes: result.visemes,
          languageLabel: result.outputLanguage,
        );
      }
    } catch (e) {
      avatarNotifier.setTranscribing(false);
      final is402 = e is DioException && e.response?.statusCode == 402;
      state = state.copyWith(
        isStreaming: false,
        needsUpgrade: is402,
        errorMessage: is402 ? 'Free credits exhausted.' : 'Voice chat failed: $e',
        messages: [
          for (final m in state.messages)
            if (m.id == userMsgId)
              m.copyWith(content: 'Voice message (failed)', isStreaming: false)
            else if (m.id == aiMsgId)
              m.copyWith(content: 'Could not process voice query.', isStreaming: false)
            else
              m,
        ],
      );
    }
  }

  void _updateAssistantBubble(
    String id,
    String content, {
    required bool isStreaming,
    List<RemedyItem> savedRemedies = const [],
    String? audioBase64,
    String? audioMimeType,
    List<VisemeCue> visemes = const [],
  }) {
    state = state.copyWith(
      messages: [
        for (final msg in state.messages)
          if (msg.id == id)
            msg.copyWith(
              content: content,
              isStreaming: isStreaming,
              savedRemedies: savedRemedies.isNotEmpty ? savedRemedies : msg.savedRemedies,
              audioBase64: audioBase64 ?? msg.audioBase64,
              audioMimeType: audioMimeType ?? msg.audioMimeType,
              visemes: visemes.isNotEmpty ? visemes : msg.visemes,
            )
          else
            msg,
      ],
    );
  }

  void cancelStream() {
    _activeCancelToken?.cancel('User cancelled');
  }

  @override
  void dispose() {
    _activeCancelToken?.cancel();
    super.dispose();
  }
}
