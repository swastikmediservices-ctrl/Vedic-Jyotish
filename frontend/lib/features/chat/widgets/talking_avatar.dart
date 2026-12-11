import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lottie/lottie.dart';

import '../../../core/theme/app_theme.dart';
import '../../../providers/app_providers.dart';

/// Interactive Talking Vedic Astrologer Avatar using Lottie aura animation +
/// real-time viseme mouth-shape lip-syncing (with amplitude fallback).
class TalkingAvatar extends ConsumerStatefulWidget {
  const TalkingAvatar({super.key});

  @override
  ConsumerState<TalkingAvatar> createState() => _TalkingAvatarState();
}

class _TalkingAvatarState extends ConsumerState<TalkingAvatar>
    with SingleTickerProviderStateMixin {
  late final AnimationController _lottieController;
  bool _isCollapsed = false;

  @override
  void initState() {
    super.initState();
    _lottieController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 6),
    )..repeat();
  }

  @override
  void dispose() {
    _lottieController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;
    final avatarState = ref.watch(avatarSpeechProvider);

    final statusLabel = avatarState.isRecording
        ? 'Listening...'
        : avatarState.isTranscribing
            ? 'Transcribing...'
            : avatarState.isSpeaking
                ? 'Speaking (${avatarState.speakingLanguage ?? 'Voice'})'
                : 'Jyotish Mitra Ready';

    return AnimatedContainer(
      duration: const Duration(milliseconds: 220),
      margin: const EdgeInsets.fromLTRB(12, 8, 12, 4),
      padding: EdgeInsets.symmetric(horizontal: 14, vertical: _isCollapsed ? 8 : 10),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          colors: isDark
              ? [AppTheme.nightCard, AppTheme.nightSurface]
              : [AppTheme.sandSurface, Colors.white],
        ),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(
          color: avatarState.isRecording
              ? Colors.redAccent
              : avatarState.isSpeaking
                  ? AppTheme.saffron
                  : AppTheme.sacredGold.withValues(alpha: 0.3),
          width: avatarState.isSpeaking || avatarState.isRecording ? 1.5 : 1.0,
        ),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            children: [
              // Avatar Head + Lottie Aura
              SizedBox(
                width: _isCollapsed ? 44 : 84,
                height: _isCollapsed ? 44 : 84,
                child: Stack(
                  alignment: Alignment.center,
                  children: [
                    Lottie.asset(
                      'assets/animations/jyotish_aura.json',
                      controller: _lottieController,
                      fit: BoxFit.contain,
                    ),
                    CustomPaint(
                      key: const Key('talking_avatar_painter'),
                      size: Size(_isCollapsed ? 34 : 62, _isCollapsed ? 34 : 62),
                      painter: _AstrologerFacePainter(
                        mouthShape: avatarState.mouthShape,
                        amplitude: avatarState.amplitude,
                        isRecording: avatarState.isRecording,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 8,
                          height: 8,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: avatarState.isRecording
                                ? Colors.redAccent
                                : avatarState.isSpeaking
                                    ? AppTheme.saffron
                                    : Colors.green,
                          ),
                        ),
                        const SizedBox(width: 6),
                        Expanded(
                          child: Text(
                            statusLabel,
                            style: theme.textTheme.titleSmall?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      ],
                    ),
                    if (!_isCollapsed) ...[
                      const SizedBox(height: 3),
                      Text(
                        'Mouth state: ${avatarState.mouthShape} • Multilingual voice & lip-sync',
                        style: theme.textTheme.bodySmall?.copyWith(fontSize: 11),
                      ),
                    ],
                  ],
                ),
              ),
              if (avatarState.isSpeaking)
                IconButton(
                  tooltip: 'Stop speaking',
                  onPressed: () => ref.read(avatarSpeechProvider.notifier).stopSpeaking(),
                  icon: const Icon(Icons.volume_off_rounded, color: AppTheme.saffron),
                ),
              IconButton(
                tooltip: _isCollapsed ? 'Expand avatar' : 'Minimize avatar',
                onPressed: () => setState(() => _isCollapsed = !_isCollapsed),
                icon: Icon(_isCollapsed ? Icons.expand_more : Icons.expand_less, size: 20),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _AstrologerFacePainter extends CustomPainter {
  _AstrologerFacePainter({
    required this.mouthShape,
    required this.amplitude,
    required this.isRecording,
  });

  final String mouthShape;
  final double amplitude;
  final bool isRecording;

  @override
  void paint(Canvas canvas, Size size) {
    final cx = size.width / 2;
    final cy = size.height / 2;
    final radius = size.width * 0.44;

    // Warm face disc
    final facePaint = Paint()..color = const Color(0xFFF6D2B0);
    canvas.drawCircle(Offset(cx, cy), radius, facePaint);

    // Golden turban / crown arc
    final turbanPaint = Paint()
      ..color = isRecording ? Colors.redAccent : AppTheme.saffron
      ..style = PaintingStyle.fill;
    final turbanPath = Path()
      ..addArc(
        Rect.fromCircle(center: Offset(cx, cy - radius * 0.1), radius: radius * 1.02),
        3.14159,
        3.14159,
      );
    canvas.drawPath(turbanPath, turbanPaint);

    // Sacred Tilak mark
    final tilakPaint = Paint()
      ..color = Colors.red.shade700
      ..strokeWidth = size.width * 0.045
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(
      Offset(cx, cy - radius * 0.45),
      Offset(cx, cy - radius * 0.18),
      tilakPaint,
    );

    // Calm eyes
    final eyePaint = Paint()..color = const Color(0xFF2B1D16);
    final eyeOffsetX = radius * 0.34;
    final eyeY = cy - radius * 0.04;
    final eyeR = radius * 0.09;
    canvas.drawCircle(Offset(cx - eyeOffsetX, eyeY), eyeR, eyePaint);
    canvas.drawCircle(Offset(cx + eyeOffsetX, eyeY), eyeR, eyePaint);

    // Viseme-driven mouth shape
    final mouthCenter = Offset(cx, cy + radius * 0.42);
    final lipStroke = Paint()
      ..color = const Color(0xFF7D2E20)
      ..style = PaintingStyle.stroke
      ..strokeWidth = size.width * 0.045
      ..strokeCap = StrokeCap.round;
    final mouthFill = Paint()
      ..color = const Color(0xFF4A1812)
      ..style = PaintingStyle.fill;

    final boost = 1.0 + amplitude * 0.25;

    switch (mouthShape) {
      case 'open_aa':
        final rect = Rect.fromCenter(
          center: mouthCenter,
          width: radius * 0.48,
          height: radius * 0.38 * boost,
        );
        canvas.drawOval(rect, mouthFill);
        canvas.drawOval(rect, lipStroke);
        break;
      case 'round_oo':
        final r = radius * 0.17 * boost;
        canvas.drawCircle(mouthCenter, r, mouthFill);
        canvas.drawCircle(mouthCenter, r, lipStroke);
        break;
      case 'wide_ee':
        final rect = Rect.fromCenter(
          center: mouthCenter,
          width: radius * 0.62,
          height: radius * 0.18 * boost,
        );
        canvas.drawRRect(RRect.fromRectAndRadius(rect, const Radius.circular(8)), mouthFill);
        canvas.drawRRect(RRect.fromRectAndRadius(rect, const Radius.circular(8)), lipStroke);
        break;
      case 'fv':
      case 'th':
        final rect = Rect.fromCenter(
          center: mouthCenter,
          width: radius * 0.44,
          height: radius * 0.12 * boost,
        );
        canvas.drawRRect(RRect.fromRectAndRadius(rect, const Radius.circular(5)), mouthFill);
        canvas.drawRRect(RRect.fromRectAndRadius(rect, const Radius.circular(5)), lipStroke);
        break;
      case 'closed_mbp':
        canvas.drawLine(
          Offset(cx - radius * 0.28, mouthCenter.dy),
          Offset(cx + radius * 0.28, mouthCenter.dy),
          lipStroke,
        );
        break;
      case 'neutral':
        final rect = Rect.fromCenter(
          center: mouthCenter,
          width: radius * 0.38,
          height: radius * 0.16 * boost,
        );
        canvas.drawOval(rect, mouthFill);
        break;
      case 'rest':
      default:
        final smilePath = Path()
          ..moveTo(cx - radius * 0.28, mouthCenter.dy - radius * 0.04)
          ..quadraticBezierTo(
            cx,
            mouthCenter.dy + radius * 0.14,
            cx + radius * 0.28,
            mouthCenter.dy - radius * 0.04,
          );
        canvas.drawPath(smilePath, lipStroke);
        break;
    }
  }

  @override
  bool shouldRepaint(covariant _AstrologerFacePainter oldDelegate) {
    return oldDelegate.mouthShape != mouthShape ||
        (oldDelegate.amplitude - amplitude).abs() > 0.02 ||
        oldDelegate.isRecording != isRecording;
  }
}
