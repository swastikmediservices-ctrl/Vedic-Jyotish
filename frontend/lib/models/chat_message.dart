import 'voice_chat_model.dart';

/// Chat messages, SSE streaming events, and saved Vedic remedies.
class RemedyItem {
  const RemedyItem({
    required this.id,
    required this.title,
    required this.description,
    required this.isCompleted,
    this.createdAt,
  });

  final int id;
  final String title;
  final String description;
  final bool isCompleted;
  final String? createdAt;

  RemedyItem copyWith({bool? isCompleted}) {
    return RemedyItem(
      id: id,
      title: title,
      description: description,
      isCompleted: isCompleted ?? this.isCompleted,
      createdAt: createdAt,
    );
  }

  factory RemedyItem.fromJson(Map<String, dynamic> json) {
    return RemedyItem(
      id: (json['id'] as num).toInt(),
      title: json['title'] as String? ?? '',
      description: json['description'] as String? ?? '',
      isCompleted: json['is_completed'] as bool? ?? false,
      createdAt: json['created_at'] as String?,
    );
  }
}

class ChatMessageModel {
  const ChatMessageModel({
    required this.id,
    required this.role,
    required this.content,
    this.isStreaming = false,
    this.isVoice = false,
    this.detectedLanguage,
    this.savedRemedies = const [],
    this.audioBase64,
    this.audioMimeType,
    this.visemes = const [],
    this.createdAt,
  });

  final String id;
  final String role; // 'user' or 'assistant'
  final String content;
  final bool isStreaming;
  final bool isVoice;
  final String? detectedLanguage;
  final List<RemedyItem> savedRemedies;
  final String? audioBase64;
  final String? audioMimeType;
  final List<VisemeCue> visemes;
  final String? createdAt;

  bool get isUser => role == 'user';
  bool get hasAudio => audioBase64 != null && audioBase64!.isNotEmpty;

  ChatMessageModel copyWith({
    String? content,
    bool? isStreaming,
    bool? isVoice,
    String? detectedLanguage,
    List<RemedyItem>? savedRemedies,
    String? audioBase64,
    String? audioMimeType,
    List<VisemeCue>? visemes,
  }) {
    return ChatMessageModel(
      id: id,
      role: role,
      content: content ?? this.content,
      isStreaming: isStreaming ?? this.isStreaming,
      isVoice: isVoice ?? this.isVoice,
      detectedLanguage: detectedLanguage ?? this.detectedLanguage,
      savedRemedies: savedRemedies ?? this.savedRemedies,
      audioBase64: audioBase64 ?? this.audioBase64,
      audioMimeType: audioMimeType ?? this.audioMimeType,
      visemes: visemes ?? this.visemes,
      createdAt: createdAt,
    );
  }

  factory ChatMessageModel.fromApiJson(Map<String, dynamic> json) {
    return ChatMessageModel(
      id: '${json['id']}',
      role: json['role'] as String? ?? 'assistant',
      content: json['content'] as String? ?? '',
      createdAt: json['created_at'] as String?,
    );
  }
}

class SseEvent {
  const SseEvent({required this.event, required this.data});

  final String event;
  final Map<String, dynamic> data;
}
