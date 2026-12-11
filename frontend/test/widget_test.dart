import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:vedic_jyotish_app/app.dart';
import 'package:vedic_jyotish_app/core/network/sse_client.dart';
import 'package:vedic_jyotish_app/models/billing_model.dart';
import 'package:vedic_jyotish_app/models/chat_message.dart';
import 'package:vedic_jyotish_app/models/daily_insight_model.dart';
import 'package:vedic_jyotish_app/models/kundli_model.dart';
import 'package:vedic_jyotish_app/models/nominatim_place.dart';
import 'package:vedic_jyotish_app/models/panchang_model.dart';
import 'package:vedic_jyotish_app/models/user_profile.dart';
import 'package:vedic_jyotish_app/models/voice_chat_model.dart';
import 'package:vedic_jyotish_app/providers/app_providers.dart';
import 'package:vedic_jyotish_app/services/astrology_api_service.dart';
import 'package:vedic_jyotish_app/services/nominatim_service.dart';
import 'package:vedic_jyotish_app/services/voice_services.dart';

class MockAstrologyApiService extends Mock implements AstrologyApiService {}

class MockNominatimService extends Mock implements NominatimService {}

class FakeBirthDetails extends Fake implements BirthDetails {}

class FakeVoiceRecorderService implements VoiceRecorderService {
  bool recording = false;

  @override
  Future<bool> hasPermission() async => true;

  @override
  Future<void> startRecording() async {
    recording = true;
  }

  @override
  Future<RecordedAudioClip?> stopRecording() async {
    recording = false;
    return RecordedAudioClip(
      bytes: Uint8List.fromList([1, 2, 3, 4]),
      mimeType: 'audio/mp4',
      filename: 'test_voice.m4a',
    );
  }

  @override
  Future<void> dispose() async {}
}

class FakeVoicePlayerService implements VoicePlayerService {
  final _posController = StreamController<Duration>.broadcast();
  final _completeController = StreamController<void>.broadcast();
  Uint8List? lastPlayedBytes;

  @override
  Stream<Duration> get positionStream => _posController.stream;

  @override
  Stream<void> get completeStream => _completeController.stream;

  void emitPosition(Duration pos) => _posController.add(pos);
  void emitComplete() => _completeController.add(null);

  @override
  Future<void> playBytes(Uint8List bytes, {String mimeType = 'audio/mpeg'}) async {
    lastPlayedBytes = bytes;
  }

  @override
  Future<void> stop() async {}

  @override
  Future<void> dispose() async {
    await _posController.close();
    await _completeController.close();
  }
}

KundliModel _sampleKundli() {
  return KundliModel.fromJson({
    'metadata': {'ayanamsa_dms': "23°43'21\"", 'cached': true},
    'lagna': {
      'rashi': {'id': 4, 'sanskrit': 'Karka', 'english': 'Cancer', 'degree_in_rashi_dms': "09°53'05\""},
      'nakshatra': {'name': 'Pushya'},
    },
    'houses': [
      for (int i = 0; i < 12; i++)
        {
          'house_number': i + 1,
          'rashi': {
            'id': ((3 + i) % 12) + 1,
            'sanskrit': 'Rashi${((3 + i) % 12) + 1}',
            'english': 'Sign',
            'lord': 'Moon',
          },
          'planets': i == 0 ? ['Ketu'] : <String>[],
        }
    ],
    'planets': [
      {
        'name': 'Sun',
        'sanskrit_name': 'Surya',
        'house': 11,
        'rashi': {'id': 2, 'sanskrit': 'Vrishabha', 'english': 'Taurus', 'degree_in_rashi_dms': "00°23'21\""},
        'nakshatra': {'name': 'Krittika', 'pada': 2},
        'is_retrograde': false,
      },
      {
        'name': 'Moon',
        'sanskrit_name': 'Chandra',
        'house': 6,
        'rashi': {'id': 9, 'sanskrit': 'Dhanu', 'english': 'Sagittarius', 'degree_in_rashi_dms': "29°50'32\""},
        'nakshatra': {'name': 'Uttara Ashadha', 'pada': 1},
        'is_retrograde': false,
      },
      {
        'name': 'Mercury',
        'sanskrit_name': 'Budha',
        'house': 10,
        'rashi': {'id': 1, 'sanskrit': 'Mesha', 'english': 'Aries', 'degree_in_rashi_dms': "14°19'30\""},
        'nakshatra': {'name': 'Bharani', 'pada': 1},
        'is_retrograde': true,
      },
    ],
    'vimshottari_dasha': {
      'birth_nakshatra': 'Uttara Ashadha',
      'balance_at_birth': {'lord': 'Sun', 'years': 4, 'months': 7, 'days': 0},
      'current_mahadasha': {'lord': 'Rahu'},
      'current_antardasha': {'lord': 'Sun'},
      'mahadashas': [
        {
          'lord': 'Rahu',
          'start_date': '2011-12-10',
          'end_date': '2029-12-09',
          'total_years': 18,
          'is_birth_dasha': false,
          'antardashas': [
            {'lord': 'Sun', 'start_date': '2026-06-28', 'end_date': '2027-05-23'},
          ],
        }
      ],
    },
  });
}

PanchangModel _samplePanchang() {
  return PanchangModel.fromJson({
    'metadata': {
      'date': '2026-12-10',
      'sunrise': '2026-12-10T07:03:00+05:30',
      'sunset': '2026-12-10T17:25:00+05:30',
    },
    'vara': {'sanskrit': 'Guruvara', 'english': 'Thursday', 'lord': 'Jupiter'},
    'tithi': {
      'name': 'Pratipada',
      'paksha': 'Shukla Paksha',
      'progress_percent': 65.0,
      'end_time': '2026-12-10T08:46:33+05:30',
    },
    'nakshatra': {
      'name': 'Mula',
      'pada': 2,
      'lord': 'Ketu',
      'progress_percent': 42.0,
      'end_time': '2026-12-10T23:58:23+05:30',
    },
    'yoga': {'name': 'Shula', 'progress_percent': 80.0, 'end_time': '2026-12-10T09:24:46+05:30'},
    'karana': {
      'name': 'Bava',
      'type': 'Movable (Chara)',
      'progress_percent': 30.0,
      'end_time': '2026-12-10T08:46:33+05:30',
    },
  });
}

DailyInsightModel _sampleInsight() {
  return const DailyInsightModel(
    date: '2026-12-10',
    moonSign: 'Dhanu (Sagittarius)',
    moonNakshatra: 'Uttara Ashadha (Pada 1)',
    horoscope: 'Today favors steady planning and thoughtful communication.',
    luckyColour: 'Saffron Yellow',
    luckyNumber: 3,
    practicalTip: 'Focus on one meaningful priority before noon.',
  );
}

void main() {
  setUpAll(() {
    registerFallbackValue(FakeBirthDetails());
    registerFallbackValue(Uint8List(0));
  });

  test('parseSseByteStream decodes metadata, delta, and done events', () async {
    final ssePayload = [
      'event: metadata\n',
      'data: {"lagna":"Karka"}\n\n',
      'event: delta\n',
      'data: {"text":"Namaste! "}\n\n',
      'event: delta\n',
      'data: {"text":"Aapka din shubh rahe."}\n\n',
      'event: done\n',
      'data: {"full_text":"Namaste! Aapka din shubh rahe.","saved_remedies":[]}\n\n',
    ];
    final stream = Stream<List<int>>.fromIterable(ssePayload.map(utf8.encode));
    final events = await parseSseByteStream(stream).toList();

    expect(events.length, 4);
    expect(events[0].event, 'metadata');
    expect(events[0].data['lagna'], 'Karka');
    expect(events[1].data['text'], 'Namaste! ');
    expect(events[3].event, 'done');
  });

  testWidgets('Onboarding allows phone auth + Nominatim birth place search', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final mockNominatim = MockNominatimService();
    final mockApi = MockAstrologyApiService();

    when(() => mockNominatim.searchPlaces('Jaipur')).thenAnswer(
      (_) async => const [
        NominatimPlace(
          displayName: 'Jaipur, Rajasthan, India',
          latitude: 26.9124,
          longitude: 75.7873,
          countryCode: 'in',
        ),
      ],
    );
    when(() => mockApi.fetchChatHistory(limit: any(named: 'limit'))).thenAnswer((_) async => []);
    when(() => mockApi.fetchKundli(birthDetails: any(named: 'birthDetails')))
        .thenAnswer((_) async => _sampleKundli());
    when(() => mockApi.fetchPanchang(birthDetails: any(named: 'birthDetails')))
        .thenAnswer((_) async => _samplePanchang());
    when(
      () => mockApi.fetchDailyInsight(
        birthDetails: any(named: 'birthDetails'),
        language: any(named: 'language'),
      ),
    ).thenAnswer((_) async => _sampleInsight());
    when(() => mockApi.fetchRemedies()).thenAnswer((_) async => []);
    when(() => mockApi.fetchBillingStatus()).thenAnswer(
      (_) async => const BillingStatus(
        userId: 'u_onboard',
        freeCredits: 5,
        planName: 'free',
        hasActiveUnlimitedPlan: false,
      ),
    );
    when(() => mockApi.fetchBillingPlans()).thenAnswer((_) async => const []);

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          sharedPreferencesProvider.overrideWithValue(prefs),
          nominatimServiceProvider.overrideWithValue(mockNominatim),
          astrologyApiServiceProvider.overrideWithValue(mockApi),
          voiceRecorderServiceProvider.overrideWithValue(FakeVoiceRecorderService()),
          voicePlayerServiceProvider.overrideWithValue(FakeVoicePlayerService()),
        ],
        child: const VedicJyotishApp(),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));

    final settingsBtn = find.text('Server & JWT Token Settings');
    await tester.ensureVisible(settingsBtn);
    await tester.tap(settingsBtn);
    await tester.pump();

    final devSecretField = find.byKey(const Key('dev_secret_input'));
    await tester.ensureVisible(devSecretField);
    await tester.enterText(devSecretField, 'dev-secret-at-least-32-bytes-long');

    final phoneField = find.byKey(const Key('phone_input'));
    await tester.ensureVisible(phoneField);
    await tester.enterText(phoneField, '+919876543210');

    final phoneContinueBtn = find.byKey(const Key('phone_continue_btn'));
    await tester.ensureVisible(phoneContinueBtn);
    await tester.tap(phoneContinueBtn);
    await tester.pump();

    expect(find.text('Your Birth Details'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('name_input')), 'Aarav');
    await tester.enterText(find.byKey(const Key('birth_place_input')), 'Jaipur');
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump();

    final jaipurSuggestion = find.text('Jaipur, Rajasthan, India');
    expect(jaipurSuggestion, findsOneWidget);
    await tester.ensureVisible(jaipurSuggestion);
    await tester.tap(jaipurSuggestion);
    await tester.pump();

    final completeBtn = find.byKey(const Key('complete_onboarding_btn'));
    await tester.ensureVisible(completeBtn);
    await tester.tap(completeBtn);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));

    expect(find.text('Jyotish Mitra AI'), findsOneWidget);
    expect(find.text('AI Chat'), findsOneWidget);
    expect(find.text('Daily Home'), findsOneWidget);
    expect(find.text('Kundli & Remedies'), findsOneWidget);
  });

  testWidgets('3-tab navigation, voice chat mic, Talking Avatar viseme lip-sync, and Kundli render',
      (tester) async {
    const session = UserSession(
      userId: 'u_1',
      name: 'Aarav',
      authProvider: 'phone',
      jwtToken: 'fake.jwt.token',
      apiBaseUrl: 'http://127.0.0.1:8000',
      birthDetails: BirthDetails(
        dateOfBirth: '1990-05-15',
        timeOfBirth: '10:30:00',
        latitude: 28.6139,
        longitude: 77.2090,
        placeName: 'New Delhi, India',
      ),
    );
    SharedPreferences.setMockInitialValues({
      'vedic_jyotish_session_v1': jsonEncode(session.toJson()),
    });
    final prefs = await SharedPreferences.getInstance();
    final mockApi = MockAstrologyApiService();
    final fakeRecorder = FakeVoiceRecorderService();
    final fakePlayer = FakeVoicePlayerService();

    when(() => mockApi.fetchChatHistory(limit: any(named: 'limit'))).thenAnswer((_) async => []);
    when(() => mockApi.fetchKundli(birthDetails: any(named: 'birthDetails')))
        .thenAnswer((_) async => _sampleKundli());
    when(() => mockApi.fetchPanchang(birthDetails: any(named: 'birthDetails')))
        .thenAnswer((_) async => _samplePanchang());
    when(
      () => mockApi.fetchDailyInsight(
        birthDetails: any(named: 'birthDetails'),
        language: any(named: 'language'),
      ),
    ).thenAnswer((_) async => _sampleInsight());
    when(() => mockApi.fetchRemedies()).thenAnswer(
      (_) async => const [
        RemedyItem(
          id: 1,
          title: 'Surya Arghya',
          description: 'Offer water to the morning Sun.',
          isCompleted: false,
        ),
      ],
    );
    when(() => mockApi.fetchBillingStatus()).thenAnswer(
      (_) async => const BillingStatus(
        userId: 'u_1',
        freeCredits: 5,
        planName: 'free',
        hasActiveUnlimitedPlan: false,
      ),
    );
    when(() => mockApi.fetchBillingPlans()).thenAnswer(
      (_) async => const [
        BillingPlan(
          planId: 'pack_25',
          title: '25 AI Consultation Pack',
          description: 'One-time pack of 25 AI messages. No auto-renewal.',
          amountPaise: 9900,
          displayPrice: '₹99',
          currency: 'INR',
          creditsGranted: 25,
          durationDays: 0,
          autoMandate: false,
        ),
      ],
    );
    when(() => mockApi.toggleRemedy(remedyId: 1, isCompleted: true)).thenAnswer(
      (_) async => const RemedyItem(
        id: 1,
        title: 'Surya Arghya',
        description: 'Offer water to the morning Sun.',
        isCompleted: true,
      ),
    );
    when(
      () => mockApi.streamChat(
        userId: any(named: 'userId'),
        message: any(named: 'message'),
        birthDetails: any(named: 'birthDetails'),
        inputLanguage: any(named: 'inputLanguage'),
        outputLanguage: any(named: 'outputLanguage'),
        includeTts: any(named: 'includeTts'),
        cancelToken: any(named: 'cancelToken'),
      ),
    ).thenAnswer(
      (_) => Stream.fromIterable([
        const SseEvent(event: 'delta', data: {'text': 'Namaste Aarav! Career steady rahega.'}),
        const SseEvent(
          event: 'done',
          data: {'full_text': 'Namaste Aarav! Career steady rahega.', 'saved_remedies': []},
        ),
      ]),
    );
    when(
      () => mockApi.sendVoiceChat(
        userId: any(named: 'userId'),
        inputLanguage: any(named: 'inputLanguage'),
        outputLanguage: any(named: 'outputLanguage'),
        audioBytes: any(named: 'audioBytes'),
        audioMimeType: any(named: 'audioMimeType'),
        filename: any(named: 'filename'),
        birthDetails: any(named: 'birthDetails'),
        includeTts: any(named: 'includeTts'),
      ),
    ).thenAnswer(
      (_) async => VoiceChatResult(
        userTranscript: 'मेरा करियर कैसा रहेगा?',
        detectedInputLanguage: 'hi-IN',
        outputLanguage: 'en-US',
        reply: 'Your career shows steady growth during Rahu Mahadasha.',
        audioBase64: base64Encode([10, 20, 30]),
        audioMimeType: 'audio/mpeg',
        visemes: const [
          VisemeCue(offsetMs: 0, visemeId: 0, mouthShape: 'rest'),
          VisemeCue(offsetMs: 120, visemeId: 2, mouthShape: 'open_aa'),
          VisemeCue(offsetMs: 300, visemeId: 21, mouthShape: 'closed_mbp'),
        ],
        ttsProvider: 'azure',
        ttsAvailable: true,
      ),
    );

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          sharedPreferencesProvider.overrideWithValue(prefs),
          astrologyApiServiceProvider.overrideWithValue(mockApi),
          voiceRecorderServiceProvider.overrideWithValue(fakeRecorder),
          voicePlayerServiceProvider.overrideWithValue(fakePlayer),
        ],
        child: const VedicJyotishApp(),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));

    // Language dropdowns + Talking Avatar + 5 Credits badge present on Tab 1
    expect(find.byKey(const Key('input_language_dropdown')), findsOneWidget);
    expect(find.byKey(const Key('output_language_dropdown')), findsOneWidget);
    expect(find.byKey(const Key('talking_avatar_painter')), findsOneWidget);
    expect(find.byKey(const Key('credits_badge')), findsOneWidget);
    expect(find.text('5 Credits'), findsOneWidget);

    // Tap Mic to start recording -> Tap Mic again to stop & send to /api/voice-chat
    await tester.tap(find.byKey(const Key('voice_mic_btn')));
    await tester.pump();
    expect(fakeRecorder.recording, isTrue);
    expect(find.text('Listening...'), findsOneWidget);

    await tester.tap(find.byKey(const Key('voice_mic_btn')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    // Verify transcribed Hindi user bubble & English AI reply bubble + audio playback
    expect(find.text('मेरा करियर कैसा रहेगा?'), findsOneWidget);
    expect(find.text('Your career shows steady growth during Rahu Mahadasha.'), findsOneWidget);
    expect(fakePlayer.lastPlayedBytes, isNotNull);

    // Simulate audio playback reaching 150ms -> Avatar lip-sync switches to 'open_aa'
    fakePlayer.emitPosition(const Duration(milliseconds: 150));
    await tester.pump();
    expect(find.textContaining('Mouth state: open_aa'), findsOneWidget);

    fakePlayer.emitComplete();
    await tester.pump();
    expect(find.textContaining('Mouth state: rest'), findsOneWidget);

    // Tab 2: Daily Home
    await tester.tap(find.text('Daily Home'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.text('Saffron Yellow'), findsOneWidget);
    expect(find.text('Shukla Paksha Pratipada'), findsOneWidget);

    // Tab 3: Kundli & Remedies
    await tester.tap(find.text('Kundli & Remedies'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.text('Lagna Chart (D1)'), findsOneWidget);
    expect(find.text('Surya Arghya'), findsOneWidget);

    await tester.tap(find.text('South'));
    await tester.pump();
    expect(find.text('Karka\nLagna'), findsOneWidget);

    await tester.tap(find.byType(Checkbox));
    await tester.pump();
    verify(() => mockApi.toggleRemedy(remedyId: 1, isCompleted: true)).called(1);
  });
}
