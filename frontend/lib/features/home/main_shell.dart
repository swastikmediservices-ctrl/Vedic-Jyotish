import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../providers/app_providers.dart';
import '../billing/plans_sheet.dart';
import '../chat/chat_tab.dart';
import '../daily/daily_home_tab.dart';
import '../kundli/kundli_remedies_tab.dart';

/// 3-tab Bottom Navigation shell (AI Chat, Daily Home, My Kundli & Remedies).
class MainShell extends ConsumerWidget {
  const MainShell({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final tabIndex = ref.watch(activeTabIndexProvider);
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final session = ref.watch(sessionProvider);
    final billingAsync = ref.watch(billingStatusProvider);

    const titles = [
      'Jyotish Mitra AI',
      'Daily Home & Panchang',
      'My Kundli & Remedies',
    ];

    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            const Icon(Icons.auto_awesome, color: AppTheme.saffron, size: 22),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                titles[tabIndex],
                style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18),
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
        actions: [
          billingAsync.when(
            data: (status) => status == null
                ? const SizedBox.shrink()
                : Padding(
                    padding: const EdgeInsets.only(right: 4),
                    child: ActionChip(
                      key: const Key('credits_badge'),
                      avatar: const Icon(Icons.stars_rounded, size: 16, color: AppTheme.saffron),
                      label: Text(
                        status.badgeLabel,
                        style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
                      ),
                      visualDensity: VisualDensity.compact,
                      onPressed: () => showPlansBottomSheet(context),
                    ),
                  ),
            loading: () => const SizedBox.shrink(),
            error: (_, __) => const SizedBox.shrink(),
          ),
          IconButton(
            tooltip: 'Toggle Light/Dark theme',
            onPressed: () => ref.read(themeModeProvider.notifier).toggle(),
            icon: Icon(isDark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
          ),
          PopupMenuButton<String>(
            tooltip: 'Account',
            onSelected: (value) async {
              if (value == 'plans') {
                await showPlansBottomSheet(context);
              } else if (value == 'disclaimer') {
                if (!context.mounted) return;
                showDialog<void>(
                  context: context,
                  builder: (ctx) => AlertDialog(
                    title: const Text('Astrology Disclaimer'),
                    content: const Text(
                      'Vedic Astrology (Jyotish) readings, daily horoscopes, and AI guidance are for cultural, spiritual reflection, and entertainment purposes only. They do not constitute medical, legal, or financial advice.',
                    ),
                    actions: [
                      TextButton(
                        onPressed: () => Navigator.of(ctx).pop(),
                        child: const Text('Close'),
                      ),
                    ],
                  ),
                );
              } else if (value == 'logout') {
                await ref.read(sessionProvider.notifier).logout();
              }
            },
            itemBuilder: (context) => [
              PopupMenuItem(
                enabled: false,
                child: Text(
                  'Signed in as ${session?.name ?? 'Seeker'}',
                  style: const TextStyle(fontWeight: FontWeight.w600),
                ),
              ),
              const PopupMenuDivider(),
              const PopupMenuItem(
                value: 'plans',
                child: Row(
                  children: [
                    Icon(Icons.workspace_premium_outlined, size: 18),
                    SizedBox(width: 8),
                    Text('Plans & Credits'),
                  ],
                ),
              ),
              const PopupMenuItem(
                value: 'disclaimer',
                child: Row(
                  children: [
                    Icon(Icons.info_outline, size: 18),
                    SizedBox(width: 8),
                    Text('Astrology Disclaimer'),
                  ],
                ),
              ),
              const PopupMenuItem(
                value: 'logout',
                child: Row(
                  children: [
                    Icon(Icons.logout, size: 18),
                    SizedBox(width: 8),
                    Text('Reset / Sign Out'),
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
      body: IndexedStack(
        index: tabIndex,
        children: const [
          ChatTab(),
          DailyHomeTab(),
          KundliRemediesTab(),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tabIndex,
        onDestinationSelected: (idx) {
          ref.read(activeTabIndexProvider.notifier).state = idx;
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.chat_bubble_outline),
            selectedIcon: Icon(Icons.chat_bubble, color: AppTheme.saffron),
            label: 'AI Chat',
          ),
          NavigationDestination(
            icon: Icon(Icons.wb_sunny_outlined),
            selectedIcon: Icon(Icons.wb_sunny, color: AppTheme.saffron),
            label: 'Daily Home',
          ),
          NavigationDestination(
            icon: Icon(Icons.grid_view_outlined),
            selectedIcon: Icon(Icons.grid_view_rounded, color: AppTheme.saffron),
            label: 'Kundli & Remedies',
          ),
        ],
      ),
    );
  }
}
