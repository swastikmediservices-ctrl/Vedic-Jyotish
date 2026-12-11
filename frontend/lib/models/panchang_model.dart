/// Daily Panchang response model from /api/panchang.
class PanchangElement {
  const PanchangElement({
    required this.name,
    required this.progressPercent,
    this.subLabel,
    this.endTime,
  });

  final String name;
  final double progressPercent;
  final String? subLabel;
  final String? endTime;
}

class PanchangModel {
  const PanchangModel({
    required this.date,
    required this.varaSanskrit,
    required this.varaEnglish,
    required this.varaLord,
    required this.tithi,
    required this.nakshatra,
    required this.yoga,
    required this.karana,
    this.sunrise,
    this.sunset,
  });

  final String date;
  final String varaSanskrit;
  final String varaEnglish;
  final String varaLord;
  final PanchangElement tithi;
  final PanchangElement nakshatra;
  final PanchangElement yoga;
  final PanchangElement karana;
  final String? sunrise;
  final String? sunset;

  factory PanchangModel.fromJson(Map<String, dynamic> json) {
    final meta = Map<String, dynamic>.from(json['metadata'] as Map? ?? {});
    final vara = Map<String, dynamic>.from(json['vara'] as Map? ?? {});
    final tithi = Map<String, dynamic>.from(json['tithi'] as Map? ?? {});
    final nak = Map<String, dynamic>.from(json['nakshatra'] as Map? ?? {});
    final yoga = Map<String, dynamic>.from(json['yoga'] as Map? ?? {});
    final karana = Map<String, dynamic>.from(json['karana'] as Map? ?? {});

    return PanchangModel(
      date: meta['date'] as String? ?? '',
      varaSanskrit: vara['sanskrit'] as String? ?? '',
      varaEnglish: vara['english'] as String? ?? '',
      varaLord: vara['lord'] as String? ?? '',
      sunrise: meta['sunrise'] as String?,
      sunset: meta['sunset'] as String?,
      tithi: PanchangElement(
        name: '${tithi['paksha'] ?? ''} ${tithi['name'] ?? ''}'.trim(),
        progressPercent: (tithi['progress_percent'] as num?)?.toDouble() ?? 0.0,
        endTime: tithi['end_time'] as String?,
      ),
      nakshatra: PanchangElement(
        name: nak['name'] as String? ?? '',
        subLabel: 'Pada ${nak['pada'] ?? 1} • Lord: ${nak['lord'] ?? ''}',
        progressPercent: (nak['progress_percent'] as num?)?.toDouble() ?? 0.0,
        endTime: nak['end_time'] as String?,
      ),
      yoga: PanchangElement(
        name: yoga['name'] as String? ?? '',
        progressPercent: (yoga['progress_percent'] as num?)?.toDouble() ?? 0.0,
        endTime: yoga['end_time'] as String?,
      ),
      karana: PanchangElement(
        name: karana['name'] as String? ?? '',
        subLabel: karana['type'] as String?,
        progressPercent: (karana['progress_percent'] as num?)?.toDouble() ?? 0.0,
        endTime: karana['end_time'] as String?,
      ),
    );
  }
}
