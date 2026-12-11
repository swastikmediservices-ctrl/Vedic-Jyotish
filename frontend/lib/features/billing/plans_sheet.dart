import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/app_theme.dart';
import '../../providers/app_providers.dart';

/// Shows transparent one-time plans (no hidden auto-mandates) and current credit balance.
Future<void> showPlansBottomSheet(BuildContext context) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (_) => const _PlansSheet(),
  );
}

class _PlansSheet extends ConsumerStatefulWidget {
  const _PlansSheet();

  @override
  ConsumerState<_PlansSheet> createState() => _PlansSheetState();
}

class _PlansSheetState extends ConsumerState<_PlansSheet> {
  String? _loadingPlanId;
  String? _orderFeedback;

  Future<void> _initiateOrder(String planId) async {
    setState(() {
      _loadingPlanId = planId;
      _orderFeedback = null;
    });
    try {
      final order = await ref.read(astrologyApiServiceProvider).createRazorpayOrder(planId);
      if (!mounted) return;
      setState(() {
        _loadingPlanId = null;
        _orderFeedback =
            'Razorpay Order Created: ${order.orderId} (${order.plan.displayPrice}, one-time payment — auto-mandate: ${order.autoMandate}).';
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _loadingPlanId = null;
        _orderFeedback = 'Could not create Razorpay order: $e';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final statusAsync = ref.watch(billingStatusProvider);
    final plansAsync = ref.watch(billingPlansProvider);

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                children: [
                  const Icon(Icons.verified_user_outlined, color: AppTheme.saffron),
                  const SizedBox(width: 8),
                  Text(
                    'Transparent Plans & Credits',
                    style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Text(
                'Every new account starts with 5 free AI consultations. Upgrades are one-time UPI/card payments with zero hidden auto-mandates.',
                style: theme.textTheme.bodySmall,
              ),
              const SizedBox(height: 14),
              statusAsync.when(
                data: (status) => status == null
                    ? const SizedBox.shrink()
                    : Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          color: AppTheme.saffron.withValues(alpha: 0.1),
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: AppTheme.sacredGold.withValues(alpha: 0.35)),
                        ),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  status.hasActiveUnlimitedPlan
                                      ? 'Active: 30-Day Unlimited Pass'
                                      : 'Remaining AI Credits: ${status.freeCredits}',
                                  style: const TextStyle(fontWeight: FontWeight.w700),
                                ),
                                if (status.planExpiresAt != null)
                                  Text(
                                    'Valid until: ${status.planExpiresAt!.split('T').first}',
                                    style: theme.textTheme.bodySmall,
                                  ),
                              ],
                            ),
                            const Chip(
                              label: Text('No Auto-Debit', style: TextStyle(fontSize: 11)),
                              visualDensity: VisualDensity.compact,
                            ),
                          ],
                        ),
                      ),
                loading: () => const LinearProgressIndicator(),
                error: (_, __) => const SizedBox.shrink(),
              ),
              const SizedBox(height: 14),
              plansAsync.when(
                data: (plans) => Column(
                  children: [
                    for (final plan in plans)
                      Card(
                        margin: const EdgeInsets.only(bottom: 10),
                        child: Padding(
                          padding: const EdgeInsets.all(14),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Expanded(
                                    child: Text(
                                      plan.title,
                                      style: theme.textTheme.titleSmall?.copyWith(
                                        fontWeight: FontWeight.w700,
                                      ),
                                    ),
                                  ),
                                  Text(
                                    plan.displayPrice,
                                    style: theme.textTheme.titleMedium?.copyWith(
                                      color: AppTheme.saffron,
                                      fontWeight: FontWeight.w800,
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 4),
                              Text(plan.description, style: theme.textTheme.bodySmall),
                              const SizedBox(height: 10),
                              SizedBox(
                                width: double.infinity,
                                child: FilledButton(
                                  onPressed: _loadingPlanId == plan.planId
                                      ? null
                                      : () => _initiateOrder(plan.planId),
                                  style: FilledButton.styleFrom(
                                    backgroundColor: AppTheme.saffron,
                                    shape: RoundedRectangleBorder(
                                      borderRadius: BorderRadius.circular(12),
                                    ),
                                  ),
                                  child: Text(
                                    _loadingPlanId == plan.planId
                                        ? 'Creating Razorpay Order...'
                                        : 'Pay ${plan.displayPrice} (One-Time UPI / Card)',
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                  ],
                ),
                loading: () => const Center(child: CircularProgressIndicator()),
                error: (err, _) => Text('Could not load plans: $err'),
              ),
              if (_orderFeedback != null) ...[
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: AppTheme.sacredGold.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(_orderFeedback!, style: const TextStyle(fontSize: 12)),
                ),
              ],
              const SizedBox(height: 12),
              Text(
                'Disclaimer: Vedic Astrology guidance is for spiritual reflection and entertainment only; not medical, legal, or financial advice.',
                style: theme.textTheme.labelSmall,
                textAlign: TextAlign.center,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
