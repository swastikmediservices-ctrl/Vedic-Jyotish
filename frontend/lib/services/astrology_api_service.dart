import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

import '../core/network/sse_client.dart';
import '../models/billing_model.dart';
import '../models/chat_message.dart';
import '../models/daily_insight_model.dart';
import '../models/kundli_model.dart';
import '../models/panchang_model.dart';
import '../models/user_profile.dart';
import '../models/voice_chat_model.dart';

/// Client for all FastAPI Vedic Astrology backend endpoints.
class AstrologyApiService {
  AstrologyApiService({required Dio dio}) : _dio = dio;

  final Dio _dio;

  Future<KundliModel> fetchKundli({
    required BirthDetails birthDetails,
    bool forceRecalculate = false,
  }) async {
    final response = await _dio.post<Map<String, dynamic>>(
      '/api/kundli',
      data: {
        ...birthDetails.toApiJson(),
        'house_system': 'whole_sign',
        'force_recalculate': forceRecalculate,
      },
    );
    return KundliModel.fromJson(response.data ?? const {});
  }

  Future<PanchangModel> fetchPanchang({
    required BirthDetails birthDetails,
    String? dateIso,
  }) async {
    final today = dateIso ?? DateTime.now().toIso8601String().split('T').first;
    final response = await _dio.post<Map<String, dynamic>>(
      '/api/panchang',
      data: {
        'date': today,
        'latitude': birthDetails.latitude,
        'longitude': birthDetails.longitude,
        if (birthDetails.timezone != null && birthDetails.timezone!.isNotEmpty)
          'timezone': birthDetails.timezone
        else
          'timezone_offset': birthDetails.timezoneOffset,
      },
    );
    return PanchangModel.fromJson(response.data ?? const {});
  }

  Future<DailyInsightModel> fetchDailyInsight({
    required BirthDetails birthDetails,
    String language = 'English',
  }) async {
    final response = await _dio.post<Map<String, dynamic>>(
      '/api/daily-insight',
      data: {
        'birth_details': birthDetails.toApiJson(),
        'language': language,
      },
    );
    return DailyInsightModel.fromJson(response.data ?? const {});
  }

  Future<List<ChatMessageModel>> fetchChatHistory({int limit = 20}) async {
    final response = await _dio.get<List<dynamic>>(
      '/api/chat/history',
      queryParameters: {'limit': limit},
    );
    final raw = response.data ?? const [];
    return raw
        .whereType<Map>()
        .map((e) => ChatMessageModel.fromApiJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  Stream<SseEvent> streamChat({
    required String userId,
    required String message,
    BirthDetails? birthDetails,
    String inputLanguage = 'auto',
    String outputLanguage = 'auto',
    bool includeTts = false,
    CancelToken? cancelToken,
  }) {
    return postSseStream(
      dio: _dio,
      path: '/api/chat',
      cancelToken: cancelToken,
      body: {
        'user_id': userId,
        if (birthDetails != null) 'birth_details': birthDetails.toApiJson(),
        'message': message,
        'input_language': inputLanguage,
        'output_language': outputLanguage,
        'include_tts': includeTts,
        'stream': true,
      },
    );
  }

  Future<VoiceChatResult> sendVoiceChat({
    required String userId,
    required String inputLanguage,
    required String outputLanguage,
    Uint8List? audioBytes,
    String audioMimeType = 'audio/mp4',
    String filename = 'voice_query.m4a',
    String? message,
    BirthDetails? birthDetails,
    bool includeTts = true,
  }) async {
    final formMap = <String, dynamic>{
      'user_id': userId,
      'input_language': inputLanguage,
      'output_language': outputLanguage,
      'include_tts': includeTts.toString(),
      if (birthDetails != null) 'birth_details_json': jsonEncode(birthDetails.toApiJson()),
      if (message != null && message.isNotEmpty) 'message': message,
      if (audioBytes != null && audioBytes.isNotEmpty)
        'audio_file': MultipartFile.fromBytes(
          audioBytes,
          filename: filename,
          contentType: DioMediaType.parse(audioMimeType),
        ),
    };

    final response = await _dio.post<Map<String, dynamic>>(
      '/api/voice-chat',
      data: FormData.fromMap(formMap),
    );
    return VoiceChatResult.fromJson(response.data ?? const {});
  }

  Future<List<RemedyItem>> fetchRemedies() async {
    final response = await _dio.get<List<dynamic>>('/api/remedies');
    final raw = response.data ?? const [];
    return raw
        .whereType<Map>()
        .map((e) => RemedyItem.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  Future<RemedyItem> toggleRemedy({
    required int remedyId,
    required bool isCompleted,
  }) async {
    final response = await _dio.patch<Map<String, dynamic>>(
      '/api/remedies/$remedyId',
      data: {'is_completed': isCompleted},
    );
    return RemedyItem.fromJson(response.data ?? const {});
  }

  Future<List<BillingPlan>> fetchBillingPlans() async {
    final response = await _dio.get<List<dynamic>>('/api/billing/plans');
    final raw = response.data ?? const [];
    return raw
        .whereType<Map>()
        .map((e) => BillingPlan.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  }

  Future<BillingStatus> fetchBillingStatus() async {
    final response = await _dio.get<Map<String, dynamic>>('/api/billing/status');
    return BillingStatus.fromJson(response.data ?? const {});
  }

  Future<RazorpayOrderPayload> createRazorpayOrder(String planId) async {
    final response = await _dio.post<Map<String, dynamic>>(
      '/api/payments/create-order',
      data: {'plan_id': planId},
    );
    return RazorpayOrderPayload.fromJson(response.data ?? const {});
  }
}
