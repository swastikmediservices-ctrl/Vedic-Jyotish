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
    this.savedRemedies = const [],
    this.createdAt,
  });

  final String id;
  final String role; // 'user' or 'assistant'
  final String content;
  final bool isStreaming;
  final List<RemedyItem> savedRemedies;
  final String? createdAt;

  bool get isUser => role == 'user';

  ChatMessageModel copyWith({
    String? content,
    bool? isStreaming,
    List<RemedyItem>? savedRemedies,
  }) {
    return ChatMessageModel(
      id: id,
      role: role,
      content: content ?? this.content,
      isStreaming: isStreaming ?? this.isStreaming,
      savedRemedies: savedRemedies ?? this.savedRemedies,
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
