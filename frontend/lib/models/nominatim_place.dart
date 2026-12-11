/// Place result returned by OpenStreetMap Nominatim search API.
class NominatimPlace {
  const NominatimPlace({
    required this.displayName,
    required this.latitude,
    required this.longitude,
    this.countryCode,
  });

  final String displayName;
  final double latitude;
  final double longitude;
  final String? countryCode;

  /// Estimate approximate UTC offset from longitude (with exact IST +5.5 for India).
  double get estimatedTimezoneOffset {
    if (countryCode?.toLowerCase() == 'in') {
      return 5.5;
    }
    final rawHalfHours = (longitude / 15.0 * 2).round();
    return (rawHalfHours / 2.0).clamp(-12.0, 14.0);
  }

  factory NominatimPlace.fromJson(Map<String, dynamic> json) {
    final address = json['address'] as Map<String, dynamic>?;
    return NominatimPlace(
      displayName: json['display_name'] as String? ?? '',
      latitude: double.tryParse('${json['lat']}') ?? 0.0,
      longitude: double.tryParse('${json['lon']}') ?? 0.0,
      countryCode: address?['country_code'] as String?,
    );
  }
}
