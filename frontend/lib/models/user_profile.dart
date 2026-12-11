/// User birth details and authentication state persisted locally.
class BirthDetails {
  const BirthDetails({
    required this.dateOfBirth,
    required this.timeOfBirth,
    required this.latitude,
    required this.longitude,
    required this.placeName,
    this.timezoneOffset = 5.5,
    this.timezone,
  });

  final String dateOfBirth; // YYYY-MM-DD
  final String timeOfBirth; // HH:MM:SS
  final double latitude;
  final double longitude;
  final String placeName;
  final double timezoneOffset;
  final String? timezone;

  Map<String, dynamic> toApiJson() {
    return {
      'date_of_birth': dateOfBirth,
      'time_of_birth': timeOfBirth,
      'latitude': latitude,
      'longitude': longitude,
      if (timezone != null && timezone!.isNotEmpty) 'timezone': timezone else 'timezone_offset': timezoneOffset,
    };
  }

  Map<String, dynamic> toStorageJson() {
    return {
      'date_of_birth': dateOfBirth,
      'time_of_birth': timeOfBirth,
      'latitude': latitude,
      'longitude': longitude,
      'place_name': placeName,
      'timezone_offset': timezoneOffset,
      'timezone': timezone,
    };
  }

  factory BirthDetails.fromJson(Map<String, dynamic> json) {
    return BirthDetails(
      dateOfBirth: json['date_of_birth'] as String,
      timeOfBirth: json['time_of_birth'] as String,
      latitude: (json['latitude'] as num).toDouble(),
      longitude: (json['longitude'] as num).toDouble(),
      placeName: (json['place_name'] as String?) ?? 'Selected Location',
      timezoneOffset: (json['timezone_offset'] as num?)?.toDouble() ?? 5.5,
      timezone: json['timezone'] as String?,
    );
  }
}

class UserSession {
  const UserSession({
    required this.userId,
    required this.name,
    required this.authProvider,
    required this.jwtToken,
    required this.apiBaseUrl,
    this.phoneOrEmail,
    this.birthDetails,
  });

  final String userId;
  final String name;
  final String authProvider; // 'phone', 'google', or 'token'
  final String jwtToken;
  final String apiBaseUrl;
  final String? phoneOrEmail;
  final BirthDetails? birthDetails;

  bool get isOnboarded => jwtToken.isNotEmpty && birthDetails != null;

  UserSession copyWith({
    String? userId,
    String? name,
    String? authProvider,
    String? jwtToken,
    String? apiBaseUrl,
    String? phoneOrEmail,
    BirthDetails? birthDetails,
  }) {
    return UserSession(
      userId: userId ?? this.userId,
      name: name ?? this.name,
      authProvider: authProvider ?? this.authProvider,
      jwtToken: jwtToken ?? this.jwtToken,
      apiBaseUrl: apiBaseUrl ?? this.apiBaseUrl,
      phoneOrEmail: phoneOrEmail ?? this.phoneOrEmail,
      birthDetails: birthDetails ?? this.birthDetails,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'user_id': userId,
      'name': name,
      'auth_provider': authProvider,
      'jwt_token': jwtToken,
      'api_base_url': apiBaseUrl,
      'phone_or_email': phoneOrEmail,
      'birth_details': birthDetails?.toStorageJson(),
    };
  }

  factory UserSession.fromJson(Map<String, dynamic> json) {
    return UserSession(
      userId: json['user_id'] as String? ?? 'user',
      name: json['name'] as String? ?? 'Seeker',
      authProvider: json['auth_provider'] as String? ?? 'token',
      jwtToken: json['jwt_token'] as String? ?? '',
      apiBaseUrl: json['api_base_url'] as String? ?? 'http://127.0.0.1:8000',
      phoneOrEmail: json['phone_or_email'] as String?,
      birthDetails: json['birth_details'] != null
          ? BirthDetails.fromJson(Map<String, dynamic>.from(json['birth_details'] as Map))
          : null,
    );
  }
}
