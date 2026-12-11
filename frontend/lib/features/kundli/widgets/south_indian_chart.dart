import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../models/kundli_model.dart';

/// South Indian 4x4 Fixed-Rashi Kundli Chart widget.
class SouthIndianChart extends StatelessWidget {
  const SouthIndianChart({
    super.key,
    required this.kundli,
  });

  final KundliModel kundli;

  static const Map<int, List<int>> _rashiGridCoords = {
    12: [0, 0], // Meena
    1: [0, 1], // Mesha
    2: [0, 2], // Vrishabha
    3: [0, 3], // Mithuna
    4: [1, 3], // Karka
    5: [2, 3], // Simha
    6: [3, 3], // Kanya
    7: [3, 2], // Tula
    8: [3, 1], // Vrishchika
    9: [3, 0], // Dhanu
    10: [2, 0], // Makara
    11: [1, 0], // Kumbha
  };

  static const Map<int, String> _rashiShort = {
    1: 'Mes',
    2: 'Vri',
    3: 'Mit',
    4: 'Kar',
    5: 'Sim',
    6: 'Kan',
    7: 'Tul',
    8: 'Vrs',
    9: 'Dha',
    10: 'Mak',
    11: 'Kum',
    12: 'Mee',
  };

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    final planetsByRashi = <int, List<String>>{};
    for (final p in kundli.planets) {
      planetsByRashi.putIfAbsent(p.rashiId, () => []).add(p.shortCode);
    }

    return AspectRatio(
      aspectRatio: 1,
      child: Container(
        decoration: BoxDecoration(
          color: isDark ? AppTheme.nightSurface : AppTheme.sandSurface.withValues(alpha: 0.45),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppTheme.sacredGold.withValues(alpha: 0.7), width: 1.5),
        ),
        child: LayoutBuilder(
          builder: (context, constraints) {
            final cellW = constraints.maxWidth / 4;
            final cellH = constraints.maxHeight / 4;

            return Stack(
              children: [
                // Center 2x2 summary box
                Positioned(
                  left: cellW,
                  top: cellH,
                  width: cellW * 2,
                  height: cellH * 2,
                  child: Container(
                    decoration: BoxDecoration(
                      border: Border.all(color: AppTheme.sacredGold.withValues(alpha: 0.4)),
                    ),
                    padding: const EdgeInsets.all(8),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        const Icon(Icons.auto_awesome, color: AppTheme.saffron, size: 20),
                        const SizedBox(height: 4),
                        Text(
                          '${kundli.lagnaSanskrit}\nLagna',
                          textAlign: TextAlign.center,
                          style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w800),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          kundli.lagnaDegreeDms,
                          style: theme.textTheme.labelSmall,
                        ),
                      ],
                    ),
                  ),
                ),

                // 12 outer Rashi cells
                for (final entry in _rashiGridCoords.entries)
                  _buildCell(
                    context: context,
                    rashiId: entry.key,
                    row: entry.value[0],
                    col: entry.value[1],
                    cellW: cellW,
                    cellH: cellH,
                    planets: planetsByRashi[entry.key] ?? const [],
                    isLagna: entry.key == kundli.lagnaRashiId,
                  ),
              ],
            );
          },
        ),
      ),
    );
  }

  Widget _buildCell({
    required BuildContext context,
    required int rashiId,
    required int row,
    required int col,
    required double cellW,
    required double cellH,
    required List<String> planets,
    required bool isLagna,
  }) {
    final theme = Theme.of(context);
    return Positioned(
      left: col * cellW,
      top: row * cellH,
      width: cellW,
      height: cellH,
      child: Container(
        decoration: BoxDecoration(
          color: isLagna ? AppTheme.saffron.withValues(alpha: 0.12) : null,
          border: Border.all(
            color: isLagna ? AppTheme.saffron : AppTheme.sacredGold.withValues(alpha: 0.45),
            width: isLagna ? 1.5 : 0.8,
          ),
        ),
        padding: const EdgeInsets.all(4),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  _rashiShort[rashiId] ?? '$rashiId',
                  style: TextStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                    color: isLagna ? AppTheme.saffron : AppTheme.sacredGold,
                  ),
                ),
                if (isLagna)
                  const Text(
                    'As',
                    style: TextStyle(
                      fontSize: 10,
                      fontWeight: FontWeight.w900,
                      color: AppTheme.saffron,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 2),
            Expanded(
              child: Text(
                planets.join(' '),
                style: theme.textTheme.bodySmall?.copyWith(
                  fontSize: 11,
                  fontWeight: FontWeight.w600,
                  height: 1.2,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
