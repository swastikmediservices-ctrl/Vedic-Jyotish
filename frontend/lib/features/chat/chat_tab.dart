import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../models/chat_message.dart';
import '../../../models/voice_chat_model.dart';
import '../../../providers/app_providers.dart';
import '../billing/plans_sheet.dart';
import 'widgets/talking_avatar.dart';

/// Tab 1: Reva-inspired streaming AI Vedic Astrologer chat with multilingual
/// Input/Output selectors, Mic voice chat, and a Talking Lip-Syncing Avatar.
class ChatTab extends ConsumerStatefulWidget {
  const ChatTab({super.key});

  @override
  ConsumerState<ChatTab> createState() => _ChatTabState();
}

class _ChatTabState extends ConsumerState<ChatTab> {
  final _inputController = TextEditingController();
  final _scrollController = ScrollController();

  static const _englishChips = [
    'How is my career looking?',
    'When is marriage favorable?',
    'What does my current Dasha mean?',
    'Suggest a gentle daily remedy',
  ];

  static const _hindiHinglishChips = [
    'Career kaisa rahega?',
    'Shaadi kab hogi?',
    'Aaj ka din kaisa rahega?',
    'मेरा वर्तमान समय कैसा चल रहा है?',
  ];

  @override
  void dispose() {
    _inputController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _sendPrompt(String text) {
    if (text.trim().isEmpty) return;
    _inputController.clear();
    ref.read(chatProvider.notifier).sendMessage(text);
    _scrollToBottom();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent + 220,
          duration: const Duration(milliseconds: 280),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final chatState = ref.watch(chatProvider);
    final avatarState = ref.watch(avatarSpeechProvider);
    final inputLang = ref.watch(inputLanguageProvider);
    final outputLang = ref.watch(outputLanguageProvider);
    final autoSpeak = ref.watch(autoSpeakRepliesProvider);

    final chips = outputLang.startsWith('hi') || inputLang.startsWith('hi')
        ? _hindiHinglishChips
        : _englishChips;

    return Column(
      children: [
        // Independent "Speak in (Input)" and "Reply in (Output)" language dropdowns
        Container(
          padding: const EdgeInsets.fromLTRB(12, 8, 12, 8),
          decoration: BoxDecoration(
            color: AppTheme.sacredGold.withValues(alpha: 0.08),
            border: Border(
              bottom: BorderSide(color: AppTheme.sacredGold.withValues(alpha: 0.2)),
            ),
          ),
          child: Row(
            children: [
              Expanded(
                child: _LanguageDropdown(
                  dropdownKey: const Key('input_language_dropdown'),
                  label: 'Speak in (Input)',
                  value: inputLang,
                  options: SupportedLanguages.inputLanguages,
                  onChanged: (val) {
                    if (val != null) {
                      ref.read(inputLanguageProvider.notifier).state = val;
                    }
                  },
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: _LanguageDropdown(
                  dropdownKey: const Key('output_language_dropdown'),
                  label: 'Reply in (Output)',
                  value: outputLang,
                  options: SupportedLanguages.outputLanguages,
                  onChanged: (val) {
                    if (val != null) {
                      ref.read(outputLanguageProvider.notifier).state = val;
                    }
                  },
                ),
              ),
              const SizedBox(width: 4),
              IconButton(
                tooltip: autoSpeak ? 'Voice output ON' : 'Voice output OFF',
                onPressed: () {
                  ref.read(autoSpeakRepliesProvider.notifier).state = !autoSpeak;
                },
                icon: Icon(
                  autoSpeak ? Icons.volume_up_rounded : Icons.volume_off_rounded,
                  color: autoSpeak ? AppTheme.saffron : Colors.grey,
                  size: 20,
                ),
              ),
            ],
          ),
        ),

        // Interactive Talking & Lip-Syncing Avatar
        const TalkingAvatar(),

        if (chatState.errorMessage != null)
          MaterialBanner(
            content: Text(chatState.errorMessage!, style: const TextStyle(fontSize: 12)),
            actions: [
              if (chatState.needsUpgrade)
                TextButton(
                  onPressed: () => showPlansBottomSheet(context),
                  child: const Text('View Plans'),
                ),
              TextButton(
                onPressed: () => ref.read(chatProvider.notifier).loadHistory(),
                child: const Text('Retry'),
              ),
            ],
          ),

        // Chat bubbles below the avatar
        Expanded(
          child: chatState.isLoadingHistory && chatState.messages.isEmpty
              ? const Center(child: CircularProgressIndicator())
              : chatState.messages.isEmpty
                  ? _EmptyChatHero(
                      onSuggestionTap: _sendPrompt,
                      suggestions: chips,
                    )
                  : ListView.builder(
                      controller: _scrollController,
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                      itemCount: chatState.messages.length,
                      itemBuilder: (context, index) {
                        final msg = chatState.messages[index];
                        return _MessageBubble(
                          message: msg,
                          onReplayAudio: msg.hasAudio
                              ? () => ref.read(avatarSpeechProvider.notifier).speak(
                                    messageId: msg.id,
                                    audioBase64: msg.audioBase64!,
                                    mimeType: msg.audioMimeType ?? 'audio/mpeg',
                                    visemes: msg.visemes,
                                    languageLabel: msg.detectedLanguage ?? outputLang,
                                  )
                              : null,
                        );
                      },
                    ),
        ),

        // Quick-ask suggestion chips
        SizedBox(
          height: 42,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 14),
            itemCount: chips.length,
            separatorBuilder: (_, __) => const SizedBox(width: 8),
            itemBuilder: (context, index) {
              final chipText = chips[index];
              return ActionChip(
                label: Text(chipText, style: const TextStyle(fontSize: 12)),
                backgroundColor: AppTheme.saffron.withValues(alpha: 0.08),
                side: BorderSide(color: AppTheme.sacredGold.withValues(alpha: 0.35)),
                onPressed: chatState.isStreaming ? null : () => _sendPrompt(chipText),
              );
            },
          ),
        ),
        const SizedBox(height: 6),

        // Text input + Mic button + Send button
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 4, 12, 10),
            child: Row(
              children: [
                IconButton.filledTonal(
                  key: const Key('voice_mic_btn'),
                  tooltip: avatarState.isRecording ? 'Stop & send voice' : 'Tap to speak',
                  onPressed: chatState.isStreaming
                      ? null
                      : () async {
                          await ref.read(chatProvider.notifier).toggleVoiceRecording();
                          _scrollToBottom();
                        },
                  style: IconButton.styleFrom(
                    backgroundColor: avatarState.isRecording
                        ? Colors.redAccent
                        : AppTheme.sacredGold.withValues(alpha: 0.2),
                  ),
                  icon: Icon(
                    avatarState.isRecording ? Icons.stop_rounded : Icons.mic_rounded,
                    color: avatarState.isRecording ? Colors.white : AppTheme.saffron,
                  ),
                ),
                const SizedBox(width: 6),
                Expanded(
                  child: TextField(
                    key: const Key('chat_input'),
                    controller: _inputController,
                    minLines: 1,
                    maxLines: 4,
                    textInputAction: TextInputAction.send,
                    onSubmitted: chatState.isStreaming ? null : _sendPrompt,
                    decoration: InputDecoration(
                      hintText: avatarState.isRecording
                          ? 'Recording voice... tap stop to send'
                          : 'Ask or tap mic to speak...',
                      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                    ),
                  ),
                ),
                const SizedBox(width: 6),
                if (chatState.isStreaming)
                  IconButton.filled(
                    onPressed: () => ref.read(chatProvider.notifier).cancelStream(),
                    style: IconButton.styleFrom(backgroundColor: Colors.redAccent),
                    icon: const Icon(Icons.stop_rounded, color: Colors.white),
                  )
                else
                  IconButton.filled(
                    key: const Key('chat_send_btn'),
                    onPressed: () => _sendPrompt(_inputController.text),
                    style: IconButton.styleFrom(backgroundColor: AppTheme.saffron),
                    icon: const Icon(Icons.send_rounded, color: Colors.white),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _LanguageDropdown extends StatelessWidget {
  const _LanguageDropdown({
    required this.dropdownKey,
    required this.label,
    required this.value,
    required this.options,
    required this.onChanged,
  });

  final Key dropdownKey;
  final String label;
  final String value;
  final List<LanguageOption> options;
  final ValueChanged<String?> onChanged;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: theme.textTheme.labelSmall?.copyWith(
            color: AppTheme.sacredGold,
            fontWeight: FontWeight.w700,
          ),
        ),
        const SizedBox(height: 2),
        DropdownButtonFormField<String>(
          key: dropdownKey,
          initialValue: options.any((o) => o.code == value) ? value : options.first.code,
          isExpanded: true,
          isDense: true,
          decoration: const InputDecoration(
            contentPadding: EdgeInsets.symmetric(horizontal: 10, vertical: 6),
          ),
          items: [
            for (final opt in options)
              DropdownMenuItem<String>(
                value: opt.code,
                child: Text(
                  opt.label,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 12),
                ),
              ),
          ],
          onChanged: onChanged,
        ),
      ],
    );
  }
}

class _EmptyChatHero extends StatelessWidget {
  const _EmptyChatHero({
    required this.onSuggestionTap,
    required this.suggestions,
  });

  final ValueChanged<String> onSuggestionTap;
  final List<String> suggestions;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              'Namaste! Speak or type in any language',
              style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 6),
            Text(
              'Ask in Hindi, English, Tamil, Japanese, or any language — Jyotish Mitra analyzes your Kundli and replies in your chosen Output language.',
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall,
            ),
            const SizedBox(height: 14),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              alignment: WrapAlignment.center,
              children: [
                for (final q in suggestions)
                  ActionChip(
                    label: Text(q, style: const TextStyle(fontSize: 12)),
                    onPressed: () => onSuggestionTap(q),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _MessageBubble extends StatelessWidget {
  const _MessageBubble({
    required this.message,
    this.onReplayAudio,
  });

  final ChatMessageModel message;
  final VoidCallback? onReplayAudio;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;
    final isUser = message.isUser;

    final bubbleColor = isUser
        ? (isDark ? AppTheme.saffron.withValues(alpha: 0.28) : AppTheme.sandSurface)
        : (isDark ? AppTheme.nightCard : Colors.white);

    final borderColor = isUser
        ? AppTheme.saffron.withValues(alpha: 0.35)
        : AppTheme.sacredGold.withValues(alpha: 0.25);

    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.only(bottom: 12),
        constraints: BoxConstraints(
          maxWidth: MediaQuery.of(context).size.width * 0.84,
        ),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        decoration: BoxDecoration(
          color: bubbleColor,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(18),
            topRight: const Radius.circular(18),
            bottomLeft: Radius.circular(isUser ? 18 : 4),
            bottomRight: Radius.circular(isUser ? 4 : 18),
          ),
          border: Border.all(color: borderColor),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (isUser && message.isVoice)
              Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.mic_rounded, size: 13, color: AppTheme.saffron),
                    const SizedBox(width: 4),
                    Text(
                      message.detectedLanguage != null
                          ? 'Voice (${message.detectedLanguage})'
                          : 'Voice Transcript',
                      style: theme.textTheme.labelSmall?.copyWith(
                        color: AppTheme.saffron,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
              ),
            if (!isUser)
              Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.auto_awesome, size: 13, color: AppTheme.sacredGold),
                    const SizedBox(width: 4),
                    Text(
                      message.detectedLanguage != null
                          ? 'Jyotish Mitra (${message.detectedLanguage})'
                          : 'Jyotish Mitra',
                      style: theme.textTheme.labelSmall?.copyWith(
                        color: AppTheme.sacredGold,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    if (onReplayAudio != null) ...[
                      const SizedBox(width: 8),
                      InkWell(
                        onTap: onReplayAudio,
                        child: const Icon(
                          Icons.volume_up_rounded,
                          size: 16,
                          color: AppTheme.saffron,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            if (message.content.isEmpty && message.isStreaming)
              const Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  SizedBox(
                    width: 14,
                    height: 14,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  ),
                  SizedBox(width: 8),
                  Text('Reading your Kundli...', style: TextStyle(fontSize: 13)),
                ],
              )
            else
              SelectableText(
                message.isStreaming ? '${message.content} ▍' : message.content,
                style: theme.textTheme.bodyMedium?.copyWith(height: 1.45),
              ),
            if (message.savedRemedies.isNotEmpty) ...[
              const SizedBox(height: 10),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: [
                  for (final r in message.savedRemedies)
                    Chip(
                      avatar: const Icon(Icons.spa_outlined, size: 14, color: AppTheme.saffron),
                      label: Text('Saved Remedy: ${r.title}', style: const TextStyle(fontSize: 11)),
                      visualDensity: VisualDensity.compact,
                    ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
