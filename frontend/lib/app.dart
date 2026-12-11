import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/theme/app_theme.dart';
import 'features/home/main_shell.dart';
import 'features/onboarding/onboarding_screen.dart';
import 'providers/app_providers.dart';

class VedicJyotishApp extends ConsumerWidget {
  const VedicJyotishApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final themeMode = ref.watch(themeModeProvider);
    final session = ref.watch(sessionProvider);

    return MaterialApp(
      title: 'Jyotish Mitra — Vedic Astrology',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme(),
      darkTheme: AppTheme.darkTheme(),
      themeMode: themeMode,
      home: (session != null && session.isOnboarded)
          ? const MainShell()
          : const OnboardingScreen(),
    );
  }
}
