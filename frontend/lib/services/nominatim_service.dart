import 'package:dio/dio.dart';

import '../../models/nominatim_place.dart';
import '../core/config/app_config.dart';

/// Searches geographic locations via OpenStreetMap Nominatim API.
class NominatimService {
  NominatimService({Dio? dio})
      : _dio = dio ??
            Dio(
              BaseOptions(
                connectTimeout: const Duration(seconds: 10),
                receiveTimeout: const Duration(seconds: 10),
                headers: {
                  'Accept': 'application/json',
                  // Nominatim usage policy requests an identifying User-Agent.
                  'User-Agent': 'VedicJyotishApp/1.0 (astrology-app)',
                },
              ),
            );

  final Dio _dio;

  Future<List<NominatimPlace>> searchPlaces(String query) async {
    final trimmed = query.trim();
    if (trimmed.length < 2) {
      return const [];
    }

    final response = await _dio.get<List<dynamic>>(
      AppConfig.nominatimSearchUrl,
      queryParameters: {
        'q': trimmed,
        'format': 'json',
        'addressdetails': 1,
        'limit': 6,
      },
    );

    final data = response.data ?? const [];
    return data
        .whereType<Map>()
        .map((item) => NominatimPlace.fromJson(Map<String, dynamic>.from(item)))
        .toList();
  }
}
