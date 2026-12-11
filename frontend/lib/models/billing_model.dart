/// Transparent billing plans and credit status models.
class BillingPlan {
  const BillingPlan({
    required this.planId,
    required this.title,
    required this.description,
    required this.amountPaise,
    required this.displayPrice,
    required this.currency,
    required this.creditsGranted,
    required this.durationDays,
    required this.autoMandate,
  });

  final String planId;
  final String title;
  final String description;
  final int amountPaise;
  final String displayPrice;
  final String currency;
  final int creditsGranted;
  final int durationDays;
  final bool autoMandate;

  factory BillingPlan.fromJson(Map<String, dynamic> json) {
    return BillingPlan(
      planId: json['plan_id'] as String? ?? '',
      title: json['title'] as String? ?? '',
      description: json['description'] as String? ?? '',
      amountPaise: (json['amount_paise'] as num?)?.toInt() ?? 0,
      displayPrice: json['display_price'] as String? ?? '',
      currency: json['currency'] as String? ?? 'INR',
      creditsGranted: (json['credits_granted'] as num?)?.toInt() ?? 0,
      durationDays: (json['duration_days'] as num?)?.toInt() ?? 0,
      autoMandate: json['auto_mandate'] as bool? ?? false,
    );
  }
}

class BillingStatus {
  const BillingStatus({
    required this.userId,
    required this.freeCredits,
    required this.planName,
    this.planExpiresAt,
    required this.hasActiveUnlimitedPlan,
    this.autoMandateEnabled = false,
  });

  final String userId;
  final int freeCredits;
  final String planName;
  final String? planExpiresAt;
  final bool hasActiveUnlimitedPlan;
  final bool autoMandateEnabled;

  String get badgeLabel =>
      hasActiveUnlimitedPlan ? 'Unlimited Pass' : '$freeCredits Credits';

  factory BillingStatus.fromJson(Map<String, dynamic> json) {
    return BillingStatus(
      userId: json['user_id'] as String? ?? '',
      freeCredits: (json['free_credits'] as num?)?.toInt() ?? 0,
      planName: json['plan_name'] as String? ?? 'free',
      planExpiresAt: json['plan_expires_at'] as String?,
      hasActiveUnlimitedPlan: json['has_active_unlimited_plan'] as bool? ?? false,
      autoMandateEnabled: json['auto_mandate_enabled'] as bool? ?? false,
    );
  }
}

class RazorpayOrderPayload {
  const RazorpayOrderPayload({
    required this.orderId,
    required this.amountPaise,
    required this.currency,
    required this.razorpayKeyId,
    required this.plan,
    this.autoMandate = false,
  });

  final String orderId;
  final int amountPaise;
  final String currency;
  final String razorpayKeyId;
  final BillingPlan plan;
  final bool autoMandate;

  factory RazorpayOrderPayload.fromJson(Map<String, dynamic> json) {
    return RazorpayOrderPayload(
      orderId: json['order_id'] as String? ?? '',
      amountPaise: (json['amount_paise'] as num?)?.toInt() ?? 0,
      currency: json['currency'] as String? ?? 'INR',
      razorpayKeyId: json['razorpay_key_id'] as String? ?? '',
      plan: BillingPlan.fromJson(Map<String, dynamic>.from(json['plan'] as Map? ?? {})),
      autoMandate: json['auto_mandate'] as bool? ?? false,
    );
  }
}
