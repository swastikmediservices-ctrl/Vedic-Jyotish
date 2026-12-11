import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../models/kundli_model.dart';
import '../../../providers/app_providers.dart';
import 'widgets/north_indian_chart.dart';
import 'widgets/south_indian_chart.dart';

/// Tab 3: North/South Indian Kundli chart, Planetary table, Dasha timeline, and Remedies checklist.
class KundliRemediesTab extends ConsumerWidget {
  const KundliRemediesTab({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final kundliAsync = ref.watch(kundliProvider);
    final remediesAsync = ref.watch(remediesProvider);
    final isNorth = ref.watch(isNorthIndianChartProvider);

    return RefreshIndicator(
      onRefresh: () async {
        ref.invalidate(kundliProvider);
        await ref.read(remediesProvider.notifier).refresh();
      },
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // Remedies Checklist Section (top or alongside Kundli)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.spa_outlined, color: AppTheme.saffron),
                          const SizedBox(width: 8),
                          Text(
                            'My Saved Remedies',
                            style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                          ),
                        ],
                      ),
                      IconButton(
                        tooltip: 'Refresh remedies',
                        onPressed: () => ref.read(remediesProvider.notifier).refresh(),
                        icon: const Icon(Icons.refresh, size: 20),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  remediesAsync.when(
                    data: (items) {
                      if (items.isEmpty) {
                        return Text(
                          'No remedies saved yet. Ask Jyotish Mitra in AI Chat for gentle remedies and they will appear here automatically.',
                          style: theme.textTheme.bodySmall,
                        );
                      }
                      return Column(
                        children: [
                          for (final remedy in items)
                            CheckboxListTile(
                              contentPadding: EdgeInsets.zero,
                              activeColor: AppTheme.saffron,
                              value: remedy.isCompleted,
                              onChanged: (_) =>
                                  ref.read(remediesProvider.notifier).toggleCompleted(remedy),
                              title: Text(
                                remedy.title,
                                style: TextStyle(
                                  fontWeight: FontWeight.w600,
                                  decoration:
                                      remedy.isCompleted ? TextDecoration.lineThrough : null,
                                ),
                              ),
                              subtitle: Text(remedy.description, style: theme.textTheme.bodySmall),
                            ),
                        ],
                      );
                    },
                    loading: () => const Padding(
                      padding: EdgeInsets.all(12),
                      child: Center(child: CircularProgressIndicator()),
                    ),
                    error: (err, _) => Text('Could not load remedies: $err'),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),

          // Kundli Chart + Planetary Table + Dasha Timeline
          kundliAsync.when(
            data: (kundli) {
              if (kundli == null) return const SizedBox.shrink();
              return Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    'Lagna Chart (D1)',
                                    style: theme.textTheme.titleMedium?.copyWith(
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                  Text(
                                    '${kundli.lagnaSanskrit} (${kundli.lagnaEnglish}) • ${kundli.lagnaNakshatra}',
                                    style: theme.textTheme.bodySmall?.copyWith(
                                      color: AppTheme.sacredGold,
                                    ),
                                  ),
                                ],
                              ),
                              SegmentedButton<bool>(
                                showSelectedIcon: false,
                                style: ButtonStyle(
                                  visualDensity: VisualDensity.compact,
                                  textStyle: WidgetStateProperty.all(const TextStyle(fontSize: 11)),
                                ),
                                segments: const [
                                  ButtonSegment(value: true, label: Text('North')),
                                  ButtonSegment(value: false, label: Text('South')),
                                ],
                                selected: {isNorth},
                                onSelectionChanged: (sel) {
                                  ref.read(isNorthIndianChartProvider.notifier).state = sel.first;
                                },
                              ),
                            ],
                          ),
                          const SizedBox(height: 14),
                          if (isNorth)
                            NorthIndianChart(kundli: kundli)
                          else
                            SouthIndianChart(kundli: kundli),
                          const SizedBox(height: 8),
                          Text(
                            'Lahiri Ayanamsa: ${kundli.ayanamsaDms}${kundli.cached ? ' • Cached' : ''}',
                            style: theme.textTheme.labelSmall,
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  _PlanetaryTableCard(planets: kundli.planets),
                  const SizedBox(height: 16),
                  _DashaTimelineCard(kundli: kundli),
                ],
              );
            },
            loading: () => const Card(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Center(child: CircularProgressIndicator()),
              ),
            ),
            error: (err, _) => Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Text('Could not load Kundli: $err'),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _PlanetaryTableCard extends StatelessWidget {
  const _PlanetaryTableCard({required this.planets});

  final List<PlanetModel> planets;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Planetary Positions (Grahas)',
              style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 10),
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: DataTable(
                columnSpacing: 16,
                headingRowHeight: 36,
                dataRowMinHeight: 38,
                dataRowMaxHeight: 44,
                columns: const [
                  DataColumn(label: Text('Planet')),
                  DataColumn(label: Text('House')),
                  DataColumn(label: Text('Rashi')),
                  DataColumn(label: Text('Degree')),
                  DataColumn(label: Text('Nakshatra')),
                ],
                rows: [
                  for (final p in planets)
                    DataRow(
                      cells: [
                        DataCell(
                          Text(
                            p.isRetrograde ? '${p.name} (R)' : p.name,
                            style: TextStyle(
                              fontWeight: FontWeight.w600,
                              color: p.isRetrograde ? AppTheme.saffron : null,
                            ),
                          ),
                        ),
                        DataCell(Text('${p.house}')),
                        DataCell(Text(p.rashiSanskrit)),
                        DataCell(Text(p.degreeDms)),
                        DataCell(Text('${p.nakshatraName} (${p.nakshatraPada})')),
                      ],
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _DashaTimelineCard extends StatelessWidget {
  const _DashaTimelineCard({required this.kundli});

  final KundliModel kundli;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Vimshottari Dasha Timeline',
              style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 4),
            Text(
              'Birth Nakshatra: ${kundli.birthNakshatra} • Balance: ${kundli.dashaBalanceLabel}',
              style: theme.textTheme.bodySmall,
            ),
            if (kundli.currentMahadashaLord != null) ...[
              const SizedBox(height: 8),
              Chip(
                avatar: const Icon(Icons.timelapse, size: 16, color: AppTheme.saffron),
                label: Text(
                  'Active: ${kundli.currentMahadashaLord} / ${kundli.currentAntardashaLord ?? '-'}',
                  style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12),
                ),
              ),
            ],
            const SizedBox(height: 8),
            for (final maha in kundli.mahadashas)
              ExpansionTile(
                tilePadding: EdgeInsets.zero,
                title: Row(
                  children: [
                    Text(
                      maha.lord,
                      style: TextStyle(
                        fontWeight: FontWeight.w700,
                        color: maha.lord == kundli.currentMahadashaLord ? AppTheme.saffron : null,
                      ),
                    ),
                    const SizedBox(width: 8),
                    if (maha.lord == kundli.currentMahadashaLord)
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                        decoration: BoxDecoration(
                          color: AppTheme.saffron.withValues(alpha: 0.14),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: const Text(
                          'CURRENT',
                          style: TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.w800,
                            color: AppTheme.saffron,
                          ),
                        ),
                      ),
                  ],
                ),
                subtitle: Text('${maha.startDate} → ${maha.endDate} (${maha.totalYears}y)'),
                children: [
                  for (final antar in maha.antardashas)
                    ListTile(
                      dense: true,
                      title: Text('${maha.lord} - ${antar.lord}'),
                      trailing: Text(
                        '${antar.startDate} → ${antar.endDate}',
                        style: theme.textTheme.bodySmall,
                      ),
                    ),
                ],
              ),
          ],
        ),
      ),
    );
  }
}
