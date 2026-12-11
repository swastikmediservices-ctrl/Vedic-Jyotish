import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../models/chat_message.dart';
import '../../providers/app_providers.dart';

/// Tab 1: Reva-inspired ChatGPT/WhatsApp-style streaming AI Vedic Astrologer chat.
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
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent + 180,
          duration: const Duration(milliseconds: 280),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final chatState = ref.watch(chatProvider);
    final kundliAsync = ref.watch(kundliProvider);
    final selectedLang = ref.watch(chatLanguageProvider);

    final chips = selectedLang == 'English' ? _englishChips : _hindiHinglishChips;

    return Column(
      children: [
        // Top contextual chart strip + Hindi/English selector
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            color: AppTheme.sacredGold.withValues(alpha: 0.08),
            border: Border(
              bottom: BorderSide(color: AppTheme.sacredGold.withValues(alpha: 0.2)),
            ),
          ),
          child: Row(
            children: [
              const Icon(Icons.auto_awesome, size: 16, color: AppTheme.saffron),
              const SizedBox(width: 8),
              Expanded(
                child: kundliAsync.when(
                  data: (k) => Text(
                    k == null
                        ? 'Chart ready'
                        : '${k.lagnaSanskrit} Lagna • ${k.currentMahadashaLord ?? ''} Dasha',
                    style: theme.textTheme.labelMedium?.copyWith(fontWeight: FontWeight.w600),
                    overflow: TextOverflow.ellipsis,
                  ),
                  loading: () => const Text('Loading chart context...', style: TextStyle(fontSize: 12)),
                  error: (_, __) => const Text('Birth chart linked', style: TextStyle(fontSize: 12)),
                ),
              ),
              SegmentedButton<String>(
                showSelectedIcon: false,
                style: ButtonStyle(
                  visualDensity: VisualDensity.compact,
                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                  textStyle: WidgetStateProperty.all(const TextStyle(fontSize: 11)),
                ),
                segments: const [
                  ButtonSegment(value: 'Auto', label: Text('हिं/En')),
                  ButtonSegment(value: 'English', label: Text('EN')),
                ],
                selected: {selectedLang == 'English' ? 'English' : 'Auto'},
                onSelectionChanged: (sel) {
                  ref.read(chatLanguageProvider.notifier).state = sel.first;
                },
              ),
            ],
          ),
        ),

        if (chatState.errorMessage != null)
          MaterialBanner(
            content: Text(chatState.errorMessage!, style: const TextStyle(fontSize: 12)),
            actions: [
              TextButton(
                onPressed: () => ref.read(chatProvider.notifier).loadHistory(),
                child: const Text('Retry'),
              ),
            ],
          ),

        // Chat thread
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
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 16),
                      itemCount: chatState.messages.length,
                      itemBuilder: (context, index) {
                        return _MessageBubble(message: chatState.messages[index]);
                      },
                    ),
        ),

        // Quick-ask suggestion chips
        SizedBox(
          height: 44,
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

        // Message input bar
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 4, 12, 10),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    key: const Key('chat_input'),
                    controller: _inputController,
                    minLines: 1,
                    maxLines: 4,
                    textInputAction: TextInputAction.send,
                    onSubmitted: chatState.isStreaming ? null : _sendPrompt,
                    decoration: const InputDecoration(
                      hintText: 'Ask in Hindi, Hinglish, or English...',
                      contentPadding: EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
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
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 68,
              height: 68,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: LinearGradient(
                  colors: [
                    AppTheme.saffron.withValues(alpha: 0.2),
                    AppTheme.sacredGold.withValues(alpha: 0.2),
                  ],
                ),
              ),
              child: const Icon(Icons.wb_sunny_outlined, size: 34, color: AppTheme.saffron),
            ),
            const SizedBox(height: 14),
            Text(
              'Namaste! Ask Jyotish Mitra',
              style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 8),
            Text(
              'Every answer is grounded in your Lagna, 12 houses, planetary positions, Vimshottari Dasha, and today\'s Panchang.',
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium?.copyWith(color: theme.textTheme.bodySmall?.color),
            ),
            const SizedBox(height: 18),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              alignment: WrapAlignment.center,
              children: [
                for (final q in suggestions)
                  ActionChip(
                    label: Text(q),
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
  const _MessageBubble({required this.message});

  final ChatMessageModel message;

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
            if (!isUser)
              Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.auto_awesome, size: 13, color: AppTheme.sacredGold),
                    const SizedBox(width: 4),
                    Text(
                      'Jyotish Mitra',
                      style: theme.textTheme.labelSmall?.copyWith(
                        color: AppTheme.sacredGold,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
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
