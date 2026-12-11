import 'chat_message.dart';

/// Supported language / locale option for independent Input & Output dropdowns.
class LanguageOption {
  const LanguageOption({
    required this.code,
    required this.label,
  });

  final String code;
  final String label;
}

class SupportedLanguages {
  const SupportedLanguages._();

  static const List<LanguageOption> inputLanguages = [
    LanguageOption(code: 'auto', label: 'Auto Detect'),
    LanguageOption(code: 'en-US', label: 'English (US)'),
    LanguageOption(code: 'en-IN', label: 'English (India)'),
    LanguageOption(code: 'hi-IN', label: 'Hindi (हिंदी)'),
    LanguageOption(code: 'hinglish', label: 'Hinglish'),
    LanguageOption(code: 'bn-IN', label: 'Bengali (বাংলা)'),
    LanguageOption(code: 'ta-IN', label: 'Tamil (தமிழ்)'),
    LanguageOption(code: 'te-IN', label: 'Telugu (తెలుగు)'),
    LanguageOption(code: 'mr-IN', label: 'Marathi (मराठी)'),
    LanguageOption(code: 'gu-IN', label: 'Gujarati (ગુજરાતી)'),
    LanguageOption(code: 'kn-IN', label: 'Kannada (ಕನ್ನಡ)'),
    LanguageOption(code: 'ml-IN', label: 'Malayalam (മലയാളം)'),
    LanguageOption(code: 'pa-IN', label: 'Punjabi (ਪੰਜਾਬੀ)'),
    LanguageOption(code: 'es-ES', label: 'Spanish (Español)'),
    LanguageOption(code: 'fr-FR', label: 'French (Français)'),
    LanguageOption(code: 'de-DE', label: 'German (Deutsch)'),
    LanguageOption(code: 'ja-JP', label: 'Japanese (日本語)'),
    LanguageOption(code: 'ar-SA', label: 'Arabic (العربية)'),
  ];

  static const List<LanguageOption> outputLanguages = [
    LanguageOption(code: 'en-US', label: 'English (US)'),
    LanguageOption(code: 'en-IN', label: 'English (India)'),
    LanguageOption(code: 'hi-IN', label: 'Hindi (हिंदी)'),
    LanguageOption(code: 'hinglish', label: 'Hinglish'),
    LanguageOption(code: 'bn-IN', label: 'Bengali (বাংলা)'),
    LanguageOption(code: 'ta-IN', label: 'Tamil (தமிழ்)'),
    LanguageOption(code: 'te-IN', label: 'Telugu (తెలుగు)'),
    LanguageOption(code: 'mr-IN', label: 'Marathi (मराठी)'),
    LanguageOption(code: 'gu-IN', label: 'Gujarati (ગુજરાતી)'),
    LanguageOption(code: 'kn-IN', label: 'Kannada (ಕನ್ನಡ)'),
    LanguageOption(code: 'ml-IN', label: 'Malayalam (മലയാളം)'),
    LanguageOption(code: 'pa-IN', label: 'Punjabi (ਪੰਜਾਬੀ)'),
    LanguageOption(code: 'es-ES', label: 'Spanish (Español)'),
    LanguageOption(code: 'fr-FR', label: 'French (Français)'),
    LanguageOption(code: 'de-DE', label: 'German (Deutsch)'),
    LanguageOption(code: 'ja-JP', label: 'Japanese (日本語)'),
    LanguageOption(code: 'ar-SA', label: 'Arabic (العربية)'),
  ];
}

/// Single timestamped lip-sync viseme cue returned by TTS.
class VisemeCue {
  const VisemeCue({
    required this.offsetMs,
    required this.visemeId,
    required this.mouthShape,
  });

  final int offsetMs;
  final int visemeId;
  final String mouthShape; // rest, closed_mbp, fv, th, open_aa, wide_ee, round_oo, neutral

  factory VisemeCue.fromJson(Map<String, dynamic> json) {
    return VisemeCue(
      offsetMs: (json['offset_ms'] as num?)?.toInt() ?? 0,
      visemeId: (json['viseme_id'] as num?)?.toInt() ?? 0,
      mouthShape: json['mouth_shape'] as String? ?? 'rest',
    );
  }
}

/// Response from POST /api/voice-chat.
class VoiceChatResult {
  const VoiceChatResult({
    required this.userTranscript,
    required this.detectedInputLanguage,
    required this.outputLanguage,
    required this.reply,
    this.audioBase64,
    this.audioMimeType,
    this.visemes = const [],
    this.ttsProvider = 'none',
    this.ttsAvailable = false,
    this.savedRemedies = const [],
  });

  final String userTranscript;
  final String detectedInputLanguage;
  final String outputLanguage;
  final String reply;
  final String? audioBase64;
  final String? audioMimeType;
  final List<VisemeCue> visemes;
  final String ttsProvider;
  final bool ttsAvailable;
  final List<RemedyItem> savedRemedies;

  factory VoiceChatResult.fromJson(Map<String, dynamic> json) {
    final rawVisemes = json['visemes'] as List? ?? const [];
    final rawRemedies = json['saved_remedies'] as List? ?? const [];
    return VoiceChatResult(
      userTranscript: json['user_transcript'] as String? ?? '',
      detectedInputLanguage: json['detected_input_language'] as String? ?? 'auto',
      outputLanguage: json['output_language'] as String? ?? 'en-US',
      reply: json['reply'] as String? ?? '',
      audioBase64: json['audio_base64'] as String?,
      audioMimeType: json['audio_mime_type'] as String?,
      visemes: rawVisemes
          .whereType<Map>()
          .map((v) => VisemeCue.fromJson(Map<String, dynamic>.from(v)))
          .toList(),
      ttsProvider: json['tts_provider'] as String? ?? 'none',
      ttsAvailable: json['tts_available'] as bool? ?? false,
      savedRemedies: rawRemedies
          .whereType<Map>()
          .map((r) => RemedyItem.fromJson(Map<String, dynamic>.from(r)))
          .toList(),
    );
  }
}
