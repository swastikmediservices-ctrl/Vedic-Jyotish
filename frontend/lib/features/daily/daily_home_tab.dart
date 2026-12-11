import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../models/daily_insight_model.dart';
import '../../models/panchang_model.dart';
import '../../providers/app_providers.dart';

/// Tab 2: Daily Home displaying Today's Panchang (Tithi, Nakshatra, Yoga, Karana)
/// and AI-generated Daily Horoscope, Lucky Colour, and Lucky Number.
class DailyHomeTab extends ConsumerWidget {
  const DailyHomeTab({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final session = ref.watch(sessionProvider);
    final panchangAsync = ref.watch(panchangProvider);
    final insightAsync = ref.watch(dailyInsightProvider);
    final selectedLang = ref.watch(dailyInsightLanguageProvider);

    return RefreshIndicator(
      onRefresh: () async {
        ref.invalidate(panchangProvider);
        ref.invalidate(dailyInsightProvider);
      },
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Namaste, ${session?.name ?? 'Seeker'}',
                      style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      session?.birthDetails?.placeName ?? '',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
              DropdownButton<String>(
                value: selectedLang,
                underline: const SizedBox.shrink(),
                items: const [
                  DropdownMenuItem(value: 'English', child: Text('English')),
                  DropdownMenuItem(value: 'Hinglish', child: Text('Hinglish')),
                  DropdownMenuItem(value: 'Hindi', child: Text('हिंदी')),
                ],
                onChanged: (val) {
                  if (val != null) {
                    ref.read(dailyInsightLanguageProvider.notifier).state = val;
                  }
                },
              ),
            ],
          ),
          const SizedBox(height: 16),

          // Daily AI Insight Card
          insightAsync.when(
            data: (insight) => insight == null
                ? const SizedBox.shrink()
                : _DailyInsightCard(insight: insight),
            loading: () => const Card(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Center(child: CircularProgressIndicator()),
              ),
            ),
            error: (err, _) => Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Daily Insight unavailable', style: TextStyle(fontWeight: FontWeight.bold)),
                    const SizedBox(height: 4),
                    Text('$err', style: const TextStyle(fontSize: 12)),
                    TextButton(
                      onPressed: () => ref.invalidate(dailyInsightProvider),
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            ),
          ),
          const SizedBox(height: 16),

          // Today's Panchang Card
          panchangAsync.when(
            data: (panchang) => panchang == null
                ? const SizedBox.shrink()
                : _PanchangCard(panchang: panchang),
            loading: () => const Card(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Center(child: CircularProgressIndicator()),
              ),
            ),
            error: (err, _) => Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Text('Could not load Panchang: $err'),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _DailyInsightCard extends StatelessWidget {
  const _DailyInsightCard({required this.insight});

  final DailyInsightModel insight;

  Color _resolveLuckyColor(String colorName) {
    final lower = colorName.toLowerCase();
    if (lower.contains('yellow') || lower.contains('gold') || lower.contains('saffron')) {
      return AppTheme.sacredGold;
    }
    if (lower.contains('orange') || lower.contains('coral')) return AppTheme.saffron;
    if (lower.contains('red') || lower.contains('crimson')) return Colors.redAccent;
    if (lower.contains('green') || lower.contains('emerald')) return Colors.teal;
    if (lower.contains('blue') || lower.contains('navy')) return Colors.indigo;
    if (lower.contains('purple') || lower.contains('violet')) return Colors.deepPurple;
    if (lower.contains('white') || lower.contains('silver')) return Colors.blueGrey;
    return AppTheme.saffron;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colorSwatch = _resolveLuckyColor(insight.luckyColour);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.nights_stay_outlined, color: AppTheme.saffron),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Daily Moon Insight • ${insight.moonSign}',
                    style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              'Nakshatra: ${insight.moonNakshatra}',
              style: theme.textTheme.bodySmall?.copyWith(color: AppTheme.sacredGold),
            ),
            const SizedBox(height: 12),
            Text(
              insight.horoscope,
              style: theme.textTheme.bodyMedium?.copyWith(height: 1.5),
            ),
            const SizedBox(height: 16),
            Row(
              children: [
                Expanded(
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: colorSwatch.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Row(
                      children: [
                        CircleAvatar(radius: 10, backgroundColor: colorSwatch),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text('Lucky Colour', style: theme.textTheme.labelSmall),
                              Text(
                                insight.luckyColour,
                                style: const TextStyle(fontWeight: FontWeight.w700),
                                overflow: TextOverflow.ellipsis,
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.sacredGold.withValues(alpha: 0.14),
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Row(
                      children: [
                        CircleAvatar(
                          radius: 12,
                          backgroundColor: AppTheme.sacredGold,
                          child: Text(
                            '${insight.luckyNumber}',
                            style: const TextStyle(
                              color: Colors.white,
                              fontWeight: FontWeight.w800,
                              fontSize: 12,
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text('Lucky Number', style: theme.textTheme.labelSmall),
                              Text(
                                '${insight.luckyNumber}',
                                style: const TextStyle(fontWeight: FontWeight.w700),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
            if (insight.practicalTip.isNotEmpty) ...[
              const SizedBox(height: 14),
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppTheme.saffron.withValues(alpha: 0.08),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(Icons.lightbulb_outline, size: 18, color: AppTheme.saffron),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        insight.practicalTip,
                        style: theme.textTheme.bodySmall?.copyWith(fontWeight: FontWeight.w500),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _PanchangCard extends StatelessWidget {
  const _PanchangCard({required this.panchang});

  final PanchangModel panchang;

  String _formatTime(String? iso) {
    if (iso == null || !iso.contains('T')) return '--';
    final timePart = iso.split('T').last;
    return timePart.length >= 5 ? timePart.substring(0, 5) : timePart;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  "Today's Panchang",
                  style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                ),
                Chip(
                  label: Text('${panchang.varaSanskrit} (${panchang.varaEnglish})'),
                  visualDensity: VisualDensity.compact,
                ),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                const Icon(Icons.wb_twilight, size: 16, color: AppTheme.saffron),
                const SizedBox(width: 6),
                Text('Sunrise: ${_formatTime(panchang.sunrise)}', style: theme.textTheme.bodySmall),
                const SizedBox(width: 16),
                const Icon(Icons.nights_stay, size: 16, color: AppTheme.sacredGold),
                const SizedBox(width: 6),
                Text('Sunset: ${_formatTime(panchang.sunset)}', style: theme.textTheme.bodySmall),
              ],
            ),
            const Divider(height: 24),
            _PanchangRow(label: 'Tithi', element: panchang.tithi, timeFormatter: _formatTime),
            const SizedBox(height: 12),
            _PanchangRow(label: 'Nakshatra', element: panchang.nakshatra, timeFormatter: _formatTime),
            const SizedBox(height: 12),
            _PanchangRow(label: 'Yoga', element: panchang.yoga, timeFormatter: _formatTime),
            const SizedBox(height: 12),
            _PanchangRow(label: 'Karana', element: panchang.karana, timeFormatter: _formatTime),
          ],
        ),
      ),
    );
  }
}

class _PanchangRow extends StatelessWidget {
  const _PanchangRow({
    required this.label,
    required this.element,
    required this.timeFormatter,
  });

  final String label;
  final PanchangElement element;
  final String Function(String?) timeFormatter;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(label, style: theme.textTheme.labelMedium?.copyWith(color: AppTheme.sacredGold)),
            if (element.endTime != null)
              Text(
                'Ends ${timeFormatter(element.endTime)}',
                style: theme.textTheme.labelSmall,
              ),
          ],
        ),
        const SizedBox(height: 2),
        Text(
          element.name,
          style: theme.textTheme.bodyLarge?.copyWith(fontWeight: FontWeight.w600),
        ),
        if (element.subLabel != null)
          Text(element.subLabel!, style: theme.textTheme.bodySmall),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: LinearProgressIndicator(
            value: (element.progressPercent / 100.0).clamp(0.0, 1.0),
            minHeight: 5,
            backgroundColor: AppTheme.sacredGold.withValues(alpha: 0.16),
            valueColor: const AlwaysStoppedAnimation(AppTheme.saffron),
          ),
        ),
      ],
    );
  }
}
