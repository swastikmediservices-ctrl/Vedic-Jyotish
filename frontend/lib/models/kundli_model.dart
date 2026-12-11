/// Kundli response model from /api/kundli (Lagna, 12 houses, 9 Grahas, Vimshottari Dasha).
class HouseModel {
  const HouseModel({
    required this.houseNumber,
    required this.rashiId,
    required this.rashiSanskrit,
    required this.rashiEnglish,
    required this.rashiLord,
    required this.planets,
  });

  final int houseNumber;
  final int rashiId;
  final String rashiSanskrit;
  final String rashiEnglish;
  final String rashiLord;
  final List<String> planets;

  factory HouseModel.fromJson(Map<String, dynamic> json) {
    final rashi = Map<String, dynamic>.from(json['rashi'] as Map? ?? {});
    return HouseModel(
      houseNumber: (json['house_number'] as num).toInt(),
      rashiId: (rashi['id'] as num).toInt(),
      rashiSanskrit: rashi['sanskrit'] as String? ?? '',
      rashiEnglish: rashi['english'] as String? ?? '',
      rashiLord: rashi['lord'] as String? ?? '',
      planets: List<String>.from(json['planets'] as List? ?? const []),
    );
  }
}

class PlanetModel {
  const PlanetModel({
    required this.name,
    required this.sanskritName,
    required this.house,
    required this.rashiId,
    required this.rashiSanskrit,
    required this.rashiEnglish,
    required this.degreeDms,
    required this.nakshatraName,
    required this.nakshatraPada,
    required this.isRetrograde,
  });

  final String name;
  final String sanskritName;
  final int house;
  final int rashiId;
  final String rashiSanskrit;
  final String rashiEnglish;
  final String degreeDms;
  final String nakshatraName;
  final int nakshatraPada;
  final bool isRetrograde;

  String get shortCode {
    const map = {
      'Sun': 'Su',
      'Moon': 'Mo',
      'Mars': 'Ma',
      'Mercury': 'Me',
      'Jupiter': 'Ju',
      'Venus': 'Ve',
      'Saturn': 'Sa',
      'Rahu': 'Ra',
      'Ketu': 'Ke',
    };
    final base = map[name] ?? name.substring(0, 2);
    return isRetrograde ? '$base(R)' : base;
  }

  factory PlanetModel.fromJson(Map<String, dynamic> json) {
    final rashi = Map<String, dynamic>.from(json['rashi'] as Map? ?? {});
    final nak = Map<String, dynamic>.from(json['nakshatra'] as Map? ?? {});
    return PlanetModel(
      name: json['name'] as String? ?? '',
      sanskritName: json['sanskrit_name'] as String? ?? '',
      house: (json['house'] as num?)?.toInt() ?? 1,
      rashiId: (rashi['id'] as num?)?.toInt() ?? 1,
      rashiSanskrit: rashi['sanskrit'] as String? ?? '',
      rashiEnglish: rashi['english'] as String? ?? '',
      degreeDms: rashi['degree_in_rashi_dms'] as String? ?? '',
      nakshatraName: nak['name'] as String? ?? '',
      nakshatraPada: (nak['pada'] as num?)?.toInt() ?? 1,
      isRetrograde: json['is_retrograde'] as bool? ?? false,
    );
  }
}

class AntardashaModel {
  const AntardashaModel({
    required this.lord,
    required this.startDate,
    required this.endDate,
  });

  final String lord;
  final String startDate;
  final String endDate;

  factory AntardashaModel.fromJson(Map<String, dynamic> json) {
    return AntardashaModel(
      lord: json['lord'] as String? ?? '',
      startDate: json['start_date'] as String? ?? '',
      endDate: json['end_date'] as String? ?? '',
    );
  }
}

class MahadashaModel {
  const MahadashaModel({
    required this.lord,
    required this.startDate,
    required this.endDate,
    required this.totalYears,
    required this.isBirthDasha,
    required this.antardashas,
  });

  final String lord;
  final String startDate;
  final String endDate;
  final int totalYears;
  final bool isBirthDasha;
  final List<AntardashaModel> antardashas;

  factory MahadashaModel.fromJson(Map<String, dynamic> json) {
    final rawAntar = json['antardashas'] as List? ?? const [];
    return MahadashaModel(
      lord: json['lord'] as String? ?? '',
      startDate: json['start_date'] as String? ?? '',
      endDate: json['end_date'] as String? ?? '',
      totalYears: (json['total_years'] as num?)?.toInt() ?? 0,
      isBirthDasha: json['is_birth_dasha'] as bool? ?? false,
      antardashas: rawAntar
          .map((e) => AntardashaModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
    );
  }
}

class KundliModel {
  const KundliModel({
    required this.ayanamsaDms,
    required this.cached,
    required this.lagnaRashiId,
    required this.lagnaSanskrit,
    required this.lagnaEnglish,
    required this.lagnaDegreeDms,
    required this.lagnaNakshatra,
    required this.houses,
    required this.planets,
    required this.birthNakshatra,
    required this.dashaBalanceLabel,
    required this.currentMahadashaLord,
    required this.currentAntardashaLord,
    required this.mahadashas,
  });

  final String ayanamsaDms;
  final bool cached;
  final int lagnaRashiId;
  final String lagnaSanskrit;
  final String lagnaEnglish;
  final String lagnaDegreeDms;
  final String lagnaNakshatra;
  final List<HouseModel> houses;
  final List<PlanetModel> planets;
  final String birthNakshatra;
  final String dashaBalanceLabel;
  final String? currentMahadashaLord;
  final String? currentAntardashaLord;
  final List<MahadashaModel> mahadashas;

  String? get moonSignLabel {
    for (final p in planets) {
      if (p.name == 'Moon') {
        return '${p.rashiSanskrit} (${p.rashiEnglish})';
      }
    }
    return null;
  }

  factory KundliModel.fromJson(Map<String, dynamic> json) {
    final meta = Map<String, dynamic>.from(json['metadata'] as Map? ?? {});
    final lagna = Map<String, dynamic>.from(json['lagna'] as Map? ?? {});
    final lagnaRashi = Map<String, dynamic>.from(lagna['rashi'] as Map? ?? {});
    final lagnaNak = Map<String, dynamic>.from(lagna['nakshatra'] as Map? ?? {});
    final dasha = Map<String, dynamic>.from(json['vimshottari_dasha'] as Map? ?? {});
    final bal = Map<String, dynamic>.from(dasha['balance_at_birth'] as Map? ?? {});
    final curMaha = dasha['current_mahadasha'] as Map?;
    final curAntar = dasha['current_antardasha'] as Map?;

    final housesRaw = json['houses'] as List? ?? const [];
    final planetsRaw = json['planets'] as List? ?? const [];
    final mahaRaw = dasha['mahadashas'] as List? ?? const [];

    return KundliModel(
      ayanamsaDms: meta['ayanamsa_dms'] as String? ?? '',
      cached: meta['cached'] as bool? ?? false,
      lagnaRashiId: (lagnaRashi['id'] as num?)?.toInt() ?? 1,
      lagnaSanskrit: lagnaRashi['sanskrit'] as String? ?? '',
      lagnaEnglish: lagnaRashi['english'] as String? ?? '',
      lagnaDegreeDms: lagnaRashi['degree_in_rashi_dms'] as String? ?? '',
      lagnaNakshatra: lagnaNak['name'] as String? ?? '',
      houses: housesRaw
          .map((e) => HouseModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
      planets: planetsRaw
          .map((e) => PlanetModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
      birthNakshatra: dasha['birth_nakshatra'] as String? ?? '',
      dashaBalanceLabel:
          '${bal['lord'] ?? ''} (${bal['years'] ?? 0}y ${bal['months'] ?? 0}m ${bal['days'] ?? 0}d)',
      currentMahadashaLord: curMaha?['lord'] as String?,
      currentAntardashaLord: curAntar?['lord'] as String?,
      mahadashas: mahaRaw
          .map((e) => MahadashaModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
    );
  }
}
