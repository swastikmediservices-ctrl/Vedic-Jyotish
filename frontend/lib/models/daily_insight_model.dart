/// Daily AI Insight response model from /api/daily-insight.
class DailyInsightModel {
  const DailyInsightModel({
    required this.date,
    required this.moonSign,
    required this.moonNakshatra,
    required this.horoscope,
    required this.luckyColour,
    required this.luckyNumber,
    required this.practicalTip,
  });

  final String date;
  final String moonSign;
  final String moonNakshatra;
  final String horoscope;
  final String luckyColour;
  final int luckyNumber;
  final String practicalTip;

  factory DailyInsightModel.fromJson(Map<String, dynamic> json) {
    return DailyInsightModel(
      date: json['date'] as String? ?? '',
      moonSign: json['moon_sign'] as String? ?? '',
      moonNakshatra: json['moon_nakshatra'] as String? ?? '',
      horoscope: json['horoscope'] as String? ?? '',
      luckyColour: json['lucky_colour'] as String? ?? 'Saffron',
      luckyNumber: (json['lucky_number'] as num?)?.toInt() ?? 1,
      practicalTip: json['practical_tip'] as String? ?? '',
    );
  }
}
