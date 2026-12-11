import 'package:dio/dio.dart';

import '../core/network/sse_client.dart';
import '../models/chat_message.dart';
import '../models/daily_insight_model.dart';
import '../models/kundli_model.dart';
import '../models/panchang_model.dart';
import '../models/user_profile.dart';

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
        'stream': true,
      },
    );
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
}
