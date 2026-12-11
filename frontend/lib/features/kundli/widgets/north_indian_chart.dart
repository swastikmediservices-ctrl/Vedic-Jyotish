import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../models/kundli_model.dart';

/// North Indian Diamond Kundli Chart widget rendered via CustomPainter.
class NorthIndianChart extends StatelessWidget {
  const NorthIndianChart({
    super.key,
    required this.kundli,
  });

  final KundliModel kundli;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return AspectRatio(
      aspectRatio: 1,
      child: Container(
        decoration: BoxDecoration(
          color: isDark ? AppTheme.nightSurface : AppTheme.sandSurface.withValues(alpha: 0.45),
          borderRadius: BorderRadius.circular(14),
        ),
        padding: const EdgeInsets.all(8),
        child: CustomPaint(
          painter: _NorthIndianPainter(
            kundli: kundli,
            lineColor: AppTheme.sacredGold,
            textColor: isDark ? AppTheme.warmCreamText : AppTheme.espressoText,
            accentColor: AppTheme.saffron,
          ),
        ),
      ),
    );
  }
}

class _NorthIndianPainter extends CustomPainter {
  _NorthIndianPainter({
    required this.kundli,
    required this.lineColor,
    required this.textColor,
    required this.accentColor,
  });

  final KundliModel kundli;
  final Color lineColor;
  final Color textColor;
  final Color accentColor;

  static const List<Offset> _houseCenters = [
    Offset(0.50, 0.25), // House 1 (Lagna - top diamond)
    Offset(0.25, 0.11), // House 2
    Offset(0.11, 0.25), // House 3
    Offset(0.25, 0.50), // House 4 (left diamond)
    Offset(0.11, 0.75), // House 5
    Offset(0.25, 0.89), // House 6
    Offset(0.50, 0.75), // House 7 (bottom diamond)
    Offset(0.75, 0.89), // House 8
    Offset(0.89, 0.75), // House 9
    Offset(0.75, 0.50), // House 10 (right diamond)
    Offset(0.89, 0.25), // House 11
    Offset(0.75, 0.11), // House 12
  ];

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    final borderPaint = Paint()
      ..color = lineColor.withValues(alpha: 0.8)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.6;

    // Outer square
    canvas.drawRect(Rect.fromLTWH(0, 0, w, h), borderPaint);

    // Diagonals
    canvas.drawLine(Offset.zero, Offset(w, h), borderPaint);
    canvas.drawLine(Offset(w, 0), Offset(0, h), borderPaint);

    // Inner diamond
    final diamond = Path()
      ..moveTo(w / 2, 0)
      ..lineTo(0, h / 2)
      ..lineTo(w / 2, h)
      ..lineTo(w, h / 2)
      ..close();
    canvas.drawPath(diamond, borderPaint);

    final planetsByHouse = <int, List<String>>{};
    for (final p in kundli.planets) {
      planetsByHouse.putIfAbsent(p.house, () => []).add(p.shortCode);
    }

    for (final house in kundli.houses) {
      final idx = (house.houseNumber - 1).clamp(0, 11);
      final center = Offset(_houseCenters[idx].dx * w, _houseCenters[idx].dy * h);

      final planetTags = planetsByHouse[house.houseNumber] ?? const [];
      final label = house.houseNumber == 1
          ? '${house.rashiId} As\n${planetTags.join(' ')}'
          : '${house.rashiId}\n${planetTags.join(' ')}';

      final tp = TextPainter(
        text: TextSpan(
          children: [
            TextSpan(
              text: house.houseNumber == 1 ? '${house.rashiId} As' : '${house.rashiId}',
              style: TextStyle(
                color: house.houseNumber == 1 ? accentColor : lineColor,
                fontSize: 11,
                fontWeight: FontWeight.w800,
              ),
            ),
            if (planetTags.isNotEmpty)
              TextSpan(
                text: '\n${planetTags.join(' ')}',
                style: TextStyle(
                  color: textColor,
                  fontSize: 11,
                  fontWeight: FontWeight.w600,
                  height: 1.25,
                ),
              ),
          ],
          style: const TextStyle(height: 1.2),
        ),
        textAlign: TextAlign.center,
        textDirection: TextDirection.ltr,
        maxLines: 4,
      )..layout(maxWidth: w * 0.24);

      // Keep analyzer happy on unused helper variable
      assert(label.isNotEmpty);
      tp.paint(canvas, center - Offset(tp.width / 2, tp.height / 2));
    }
  }

  @override
  bool shouldRepaint(covariant _NorthIndianPainter oldDelegate) {
    return oldDelegate.kundli != kundli ||
        oldDelegate.textColor != textColor ||
        oldDelegate.lineColor != lineColor;
  }
}
