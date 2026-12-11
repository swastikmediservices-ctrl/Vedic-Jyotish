import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/config/app_config.dart';
import '../core/network/dio_client.dart';
import '../models/chat_message.dart';
import '../models/daily_insight_model.dart';
import '../models/kundli_model.dart';
import '../models/panchang_model.dart';
import '../models/user_profile.dart';
import '../services/astrology_api_service.dart';
import '../services/auth_service.dart';
import '../services/nominatim_service.dart';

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

/// Language preference for chat quick-asks and Daily Insight ('Auto', 'English', 'Hindi', 'Hinglish').
final chatLanguageProvider = StateProvider<String>((ref) => 'Auto');

/// Active BottomNavigation tab index (0 = AI Chat, 1 = Daily Home, 2 = My Kundli & Remedies).
final activeTabIndexProvider = StateProvider<int>((ref) => 0);

/// Chart style toggle on Tab 3 (true = North Indian Diamond, false = South Indian Grid).
final isNorthIndianChartProvider = StateProvider<bool>((ref) => true);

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
    // Optimistic update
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
      // Revert on failure
      state = AsyncValue.data(current);
    }
  }
}

/// Chat state + SSE streaming controller.
class ChatState {
  const ChatState({
    this.messages = const [],
    this.isLoadingHistory = false,
    this.isStreaming = false,
    this.errorMessage,
  });

  final List<ChatMessageModel> messages;
  final bool isLoadingHistory;
  final bool isStreaming;
  final String? errorMessage;

  ChatState copyWith({
    List<ChatMessageModel>? messages,
    bool? isLoadingHistory,
    bool? isStreaming,
    String? errorMessage,
    bool clearError = false,
  }) {
    return ChatState(
      messages: messages ?? this.messages,
      isLoadingHistory: isLoadingHistory ?? this.isLoadingHistory,
      isStreaming: isStreaming ?? this.isStreaming,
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

    try {
      final stream = api.streamChat(
        userId: session.userId,
        message: trimmed,
        birthDetails: session.birthDetails,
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
        }
      }

      _updateAssistantBubble(
        aiMsgId,
        buffer.isEmpty ? 'Namaste! Please ask again in a moment.' : buffer.toString(),
        isStreaming: false,
        savedRemedies: extractedRemedies,
      );
      if (extractedRemedies.isNotEmpty) {
        _ref.read(remediesProvider.notifier).mergeNewRemedies(extractedRemedies);
      }
      state = state.copyWith(isStreaming: false);
    } catch (e) {
      _updateAssistantBubble(
        aiMsgId,
        buffer.isEmpty
            ? 'Unable to connect right now. Please check your server URL or API token.'
            : buffer.toString(),
        isStreaming: false,
      );
      state = state.copyWith(
        isStreaming: false,
        errorMessage: e.toString(),
      );
    } finally {
      _activeCancelToken = null;
    }
  }

  void _updateAssistantBubble(
    String id,
    String content, {
    required bool isStreaming,
    List<RemedyItem> savedRemedies = const [],
  }) {
    state = state.copyWith(
      messages: [
        for (final msg in state.messages)
          if (msg.id == id)
            msg.copyWith(
              content: content,
              isStreaming: isStreaming,
              savedRemedies: savedRemedies.isNotEmpty ? savedRemedies : msg.savedRemedies,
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
