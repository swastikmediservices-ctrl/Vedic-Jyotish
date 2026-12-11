import 'package:dio/dio.dart';

/// Builds a configured Dio HTTP client with optional Bearer JWT authorization.
Dio createDioClient({
  required String baseUrl,
  String? jwtToken,
}) {
  final dio = Dio(
    BaseOptions(
      baseUrl: baseUrl,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 60),
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
    ),
  );

  dio.interceptors.add(
    InterceptorsWrapper(
      onRequest: (options, handler) {
        if (jwtToken != null && jwtToken.isNotEmpty) {
          options.headers['Authorization'] = 'Bearer $jwtToken';
        }
        handler.next(options);
      },
    ),
  );

  return dio;
}
