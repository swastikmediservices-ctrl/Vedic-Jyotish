import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:vedic_jyotish_app/app.dart';
import 'package:vedic_jyotish_app/core/network/sse_client.dart';
import 'package:vedic_jyotish_app/models/chat_message.dart';
import 'package:vedic_jyotish_app/models/daily_insight_model.dart';
import 'package:vedic_jyotish_app/models/kundli_model.dart';
import 'package:vedic_jyotish_app/models/nominatim_place.dart';
import 'package:vedic_jyotish_app/models/panchang_model.dart';
import 'package:vedic_jyotish_app/models/user_profile.dart';
import 'package:vedic_jyotish_app/providers/app_providers.dart';
import 'package:vedic_jyotish_app/services/astrology_api_service.dart';
import 'package:vedic_jyotish_app/services/nominatim_service.dart';

class MockAstrologyApiService extends Mock implements AstrologyApiService {}

class MockNominatimService extends Mock implements NominatimService {}

class FakeBirthDetails extends Fake implements BirthDetails {}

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

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          sharedPreferencesProvider.overrideWithValue(prefs),
          nominatimServiceProvider.overrideWithValue(mockNominatim),
          astrologyApiServiceProvider.overrideWithValue(mockApi),
        ],
        child: const VedicJyotishApp(),
      ),
    );
    await tester.pumpAndSettle();

    // Step 1: Open Token Settings, fill dev secret, enter phone, continue
    final settingsBtn = find.text('Server & JWT Token Settings');
    await tester.ensureVisible(settingsBtn);
    await tester.tap(settingsBtn);
    await tester.pumpAndSettle();

    final devSecretField = find.byKey(const Key('dev_secret_input'));
    await tester.ensureVisible(devSecretField);
    await tester.enterText(devSecretField, 'dev-secret-at-least-32-bytes-long');

    final phoneField = find.byKey(const Key('phone_input'));
    await tester.ensureVisible(phoneField);
    await tester.enterText(phoneField, '+919876543210');

    final phoneContinueBtn = find.byKey(const Key('phone_continue_btn'));
    await tester.ensureVisible(phoneContinueBtn);
    await tester.tap(phoneContinueBtn);
    await tester.pumpAndSettle();

    // Step 2: Birth details + Nominatim search
    expect(find.text('Your Birth Details'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('name_input')), 'Aarav');
    await tester.enterText(find.byKey(const Key('birth_place_input')), 'Jaipur');
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pumpAndSettle();

    final jaipurSuggestion = find.text('Jaipur, Rajasthan, India');
    expect(jaipurSuggestion, findsOneWidget);
    await tester.ensureVisible(jaipurSuggestion);
    await tester.tap(jaipurSuggestion);
    await tester.pumpAndSettle();

    final completeBtn = find.byKey(const Key('complete_onboarding_btn'));
    await tester.ensureVisible(completeBtn);
    await tester.tap(completeBtn);
    await tester.pumpAndSettle();

    // Lands on 3-tab MainShell (Tab 1: AI Chat)
    expect(find.text('Jyotish Mitra AI'), findsOneWidget);
    expect(find.text('AI Chat'), findsOneWidget);
    expect(find.text('Daily Home'), findsOneWidget);
    expect(find.text('Kundli & Remedies'), findsOneWidget);
  });

  testWidgets('3-tab navigation, SSE chat streaming, Daily Home, and Kundli/Remedies render', (tester) async {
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

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          sharedPreferencesProvider.overrideWithValue(prefs),
          astrologyApiServiceProvider.overrideWithValue(mockApi),
        ],
        child: const VedicJyotishApp(),
      ),
    );
    await tester.pumpAndSettle();

    // Tab 1: Tap quick-ask chip & verify SSE streamed reply
    await tester.tap(find.text('Career kaisa rahega?').first);
    await tester.pumpAndSettle();
    expect(find.textContaining('Namaste Aarav! Career steady rahega.'), findsOneWidget);

    // Tab 2: Daily Home
    await tester.tap(find.text('Daily Home'));
    await tester.pumpAndSettle();
    expect(find.text('Saffron Yellow'), findsOneWidget);
    expect(find.text('Shukla Paksha Pratipada'), findsOneWidget);
    expect(find.text('Mula'), findsOneWidget);

    // Tab 3: Kundli & Remedies (toggle North <-> South chart & toggle Remedy checkbox)
    await tester.tap(find.text('Kundli & Remedies'));
    await tester.pumpAndSettle();
    expect(find.text('Lagna Chart (D1)'), findsOneWidget);
    expect(find.text('Surya Arghya'), findsOneWidget);

    await tester.tap(find.text('South'));
    await tester.pumpAndSettle();
    expect(find.text('Karka\nLagna'), findsOneWidget);

    await tester.tap(find.byType(Checkbox));
    await tester.pumpAndSettle();
    verify(() => mockApi.toggleRemedy(remedyId: 1, isCompleted: true)).called(1);
  });
}
