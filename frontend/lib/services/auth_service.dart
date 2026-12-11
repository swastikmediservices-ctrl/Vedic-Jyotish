import 'dart:convert';

import 'package:crypto/crypto.dart';
import 'package:dio/dio.dart';

import '../core/config/app_config.dart';

/// Authentication helper supporting Supabase Phone OTP / OAuth tokens and local dev HS256 JWTs.
class AuthService {
  AuthService({Dio? dio}) : _dio = dio ?? Dio();

  final Dio _dio;

  bool get hasSupabaseConfig =>
      AppConfig.supabaseUrl.isNotEmpty && AppConfig.supabaseAnonKey.isNotEmpty;

  /// Send a Phone OTP via Supabase Auth when configured.
  Future<void> sendSupabasePhoneOtp(String phone) async {
    if (!hasSupabaseConfig) {
      return;
    }
    await _dio.post<void>(
      '${AppConfig.supabaseUrl}/auth/v1/otp',
      data: {'phone': phone},
      options: Options(
        headers: {
          'apikey': AppConfig.supabaseAnonKey,
          'Content-Type': 'application/json',
        },
      ),
    );
  }

  /// Verify a Phone OTP via Supabase Auth and return {access_token, user_id}.
  Future<Map<String, String>> verifySupabasePhoneOtp({
    required String phone,
    required String otpCode,
  }) async {
    final response = await _dio.post<Map<String, dynamic>>(
      '${AppConfig.supabaseUrl}/auth/v1/verify',
      data: {
        'type': 'sms',
        'phone': phone,
        'token': otpCode,
      },
      options: Options(
        headers: {
          'apikey': AppConfig.supabaseAnonKey,
          'Content-Type': 'application/json',
        },
      ),
    );
    final body = response.data ?? {};
    final user = Map<String, dynamic>.from(body['user'] as Map? ?? {});
    return {
      'access_token': body['access_token'] as String? ?? '',
      'user_id': user['id'] as String? ?? phone,
    };
  }

  /// Creates an HS256 JWT signed with a user-provided local/dev secret (for local FastAPI testing).
  String createDevHs256Jwt({
    required String userId,
    required String secret,
    String? name,
    String? email,
    String? phone,
  }) {
    final nowSec = DateTime.now().toUtc().millisecondsSinceEpoch ~/ 1000;
    final expSec = nowSec + 60 * 60 * 24 * 7;

    final headerJson = jsonEncode({'alg': 'HS256', 'typ': 'JWT'});
    final payloadJson = jsonEncode({
      'sub': userId,
      if (email != null && email.isNotEmpty) 'email': email,
      if (phone != null && phone.isNotEmpty) 'phone': phone,
      if (name != null && name.isNotEmpty) 'name': name,
      'role': 'authenticated',
      'aud': 'authenticated',
      'iat': nowSec,
      'exp': expSec,
    });

    final encodedHeader = _base64UrlNoPad(utf8.encode(headerJson));
    final encodedPayload = _base64UrlNoPad(utf8.encode(payloadJson));
    final signingInput = '$encodedHeader.$encodedPayload';

    final hmac = Hmac(sha256, utf8.encode(secret));
    final digest = hmac.convert(utf8.encode(signingInput));
    final encodedSig = _base64UrlNoPad(digest.bytes);

    return '$signingInput.$encodedSig';
  }

  /// Extracts `sub` from an existing JWT without verifying signature (client-side display only).
  String? extractSubjectFromJwt(String token) {
    final parts = token.split('.');
    if (parts.length != 3) {
      return null;
    }
    try {
      final normalized = base64Url.normalize(parts[1]);
      final decoded = utf8.decode(base64Url.decode(normalized));
      final map = jsonDecode(decoded) as Map<String, dynamic>;
      return (map['sub'] ?? map['user_id']) as String?;
    } catch (_) {
      return null;
    }
  }

  String _base64UrlNoPad(List<int> bytes) {
    return base64UrlEncode(bytes).replaceAll('=', '');
  }
}
