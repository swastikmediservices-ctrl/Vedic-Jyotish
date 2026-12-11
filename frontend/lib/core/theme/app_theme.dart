import 'package:flutter/material.dart';

/// Warm, spiritual Saffron & Gold palette inspired by Reva's serene chat-first design.
class AppTheme {
  const AppTheme._();

  static const Color saffron = Color(0xFFD96B1B);
  static const Color saffronLight = Color(0xFFFF8C3B);
  static const Color sacredGold = Color(0xFFC8963E);
  static const Color ivoryBg = Color(0xFFFFFBF4);
  static const Color sandSurface = Color(0xFFFFF4E3);
  static const Color espressoText = Color(0xFF231815);
  static const Color mutedUmber = Color(0xFF6E5C54);

  static const Color nightBg = Color(0xFF12101A);
  static const Color nightSurface = Color(0xFF1C1828);
  static const Color nightCard = Color(0xFF252035);
  static const Color warmCreamText = Color(0xFFF6EFE6);
  static const Color nightMutedText = Color(0xFFB5A9BE);

  static ThemeData lightTheme() {
    final colorScheme = ColorScheme.fromSeed(
      seedColor: saffron,
      brightness: Brightness.light,
      primary: saffron,
      secondary: sacredGold,
      surface: Colors.white,
    );

    return ThemeData(
      useMaterial3: true,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: ivoryBg,
      appBarTheme: const AppBarTheme(
        backgroundColor: ivoryBg,
        foregroundColor: espressoText,
        elevation: 0,
        centerTitle: false,
      ),
      cardTheme: CardThemeData(
        color: Colors.white,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: BorderSide(color: sacredGold.withValues(alpha: 0.25)),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: sandSurface.withValues(alpha: 0.65),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: sacredGold.withValues(alpha: 0.3)),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: sacredGold.withValues(alpha: 0.25)),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: saffron, width: 1.5),
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: Colors.white,
        indicatorColor: saffron.withValues(alpha: 0.14),
        labelTextStyle: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return TextStyle(
            fontSize: 12,
            fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
            color: selected ? saffron : mutedUmber,
          );
        }),
      ),
    );
  }

  static ThemeData darkTheme() {
    final colorScheme = ColorScheme.fromSeed(
      seedColor: saffronLight,
      brightness: Brightness.dark,
      primary: saffronLight,
      secondary: sacredGold,
      surface: nightSurface,
    );

    return ThemeData(
      useMaterial3: true,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: nightBg,
      appBarTheme: const AppBarTheme(
        backgroundColor: nightBg,
        foregroundColor: warmCreamText,
        elevation: 0,
        centerTitle: false,
      ),
      cardTheme: CardThemeData(
        color: nightCard,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: BorderSide(color: sacredGold.withValues(alpha: 0.22)),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: nightSurface,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: sacredGold.withValues(alpha: 0.25)),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: sacredGold.withValues(alpha: 0.2)),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: saffronLight, width: 1.5),
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: nightSurface,
        indicatorColor: saffronLight.withValues(alpha: 0.18),
        labelTextStyle: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return TextStyle(
            fontSize: 12,
            fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
            color: selected ? saffronLight : nightMutedText,
          );
        }),
      ),
    );
  }
}
