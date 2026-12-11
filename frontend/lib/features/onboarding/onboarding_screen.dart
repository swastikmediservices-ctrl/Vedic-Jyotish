import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/config/app_config.dart';
import '../../core/theme/app_theme.dart';
import '../../models/nominatim_place.dart';
import '../../models/user_profile.dart';
import '../../providers/app_providers.dart';

/// Clean, Reva-inspired Onboarding screen:
/// Step 1: Login (Phone / Google / Bearer JWT)
/// Step 2: Birth Details + OpenStreetMap Nominatim place search
class OnboardingScreen extends ConsumerStatefulWidget {
  const OnboardingScreen({super.key});

  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> {
  final _formKey = GlobalKey<FormState>();

  int _step = 0; // 0 = Login, 1 = Birth Details

  // Auth fields
  String _authProvider = 'phone';
  final _phoneController = TextEditingController();
  final _otpController = TextEditingController();
  final _emailController = TextEditingController();
  final _jwtController = TextEditingController();
  final _devSecretController = TextEditingController(text: AppConfig.devJwtSecret);
  final _apiBaseUrlController = TextEditingController(text: AppConfig.defaultApiBaseUrl);
  bool _otpSent = false;
  bool _showAdvancedAuth = false;
  String? _resolvedUserId;
  String? _resolvedJwt;

  // Birth details fields
  final _nameController = TextEditingController();
  final _placeController = TextEditingController();
  DateTime _selectedDob = DateTime(1995, 5, 15);
  TimeOfDay _selectedTob = const TimeOfDay(hour: 10, minute: 30);
  NominatimPlace? _selectedPlace;
  List<NominatimPlace> _placeSuggestions = const [];
  bool _isSearchingPlace = false;
  Timer? _debounce;
  bool _isSubmitting = false;
  String? _errorText;

  @override
  void dispose() {
    _debounce?.cancel();
    _phoneController.dispose();
    _otpController.dispose();
    _emailController.dispose();
    _jwtController.dispose();
    _devSecretController.dispose();
    _apiBaseUrlController.dispose();
    _nameController.dispose();
    _placeController.dispose();
    super.dispose();
  }

  void _onPlaceQueryChanged(String query) {
    _debounce?.cancel();
    if (query.trim().length < 2) {
      setState(() {
        _placeSuggestions = const [];
        _isSearchingPlace = false;
      });
      return;
    }

    setState(() => _isSearchingPlace = true);
    _debounce = Timer(const Duration(milliseconds: 450), () async {
      try {
        final results = await ref.read(nominatimServiceProvider).searchPlaces(query);
        if (!mounted) return;
        setState(() {
          _placeSuggestions = results;
          _isSearchingPlace = false;
        });
      } catch (e) {
        if (!mounted) return;
        setState(() {
          _isSearchingPlace = false;
          _errorText = 'Place search failed. Check internet or retry.';
        });
      }
    });
  }

  Future<void> _handlePhoneSignIn() async {
    setState(() => _errorText = null);
    final phone = _phoneController.text.trim();
    if (phone.isEmpty) {
      setState(() => _errorText = 'Please enter your phone number.');
      return;
    }

    final authService = ref.read(authServiceProvider);
    if (authService.hasSupabaseConfig) {
      try {
        if (!_otpSent) {
          await authService.sendSupabasePhoneOtp(phone);
          setState(() => _otpSent = true);
          return;
        }
        final res = await authService.verifySupabasePhoneOtp(
          phone: phone,
          otpCode: _otpController.text.trim(),
        );
        _resolvedJwt = res['access_token'];
        _resolvedUserId = res['user_id'];
        _authProvider = 'phone';
        setState(() => _step = 1);
      } catch (e) {
        setState(() => _errorText = 'Phone verification failed: $e');
      }
      return;
    }

    // Local / Custom token path
    if (_jwtController.text.trim().isNotEmpty) {
      final token = _jwtController.text.trim();
      _resolvedJwt = token;
      _resolvedUserId = authService.extractSubjectFromJwt(token) ?? phone;
      _authProvider = 'phone';
      setState(() => _step = 1);
      return;
    }

    final devSecret = _devSecretController.text.trim();
    if (devSecret.isNotEmpty) {
      final uid = 'phone_${phone.replaceAll(RegExp(r'[^0-9a-zA-Z]'), '')}';
      _resolvedJwt = authService.createDevHs256Jwt(
        userId: uid,
        secret: devSecret,
        phone: phone,
      );
      _resolvedUserId = uid;
      _authProvider = 'phone';
      setState(() => _step = 1);
      return;
    }

    setState(() {
      _showAdvancedAuth = true;
      _errorText =
          'Enter your Supabase/Firebase Bearer JWT or local Dev JWT Secret in Connection Settings below.';
    });
  }

  void _handleGoogleSignIn() {
    setState(() => _errorText = null);
    final authService = ref.read(authServiceProvider);

    if (_jwtController.text.trim().isNotEmpty) {
      final token = _jwtController.text.trim();
      _resolvedJwt = token;
      _resolvedUserId = authService.extractSubjectFromJwt(token) ?? 'google_user';
      _authProvider = 'google';
      setState(() => _step = 1);
      return;
    }

    final email = _emailController.text.trim().isEmpty
        ? 'seeker@vedicjyotish.app'
        : _emailController.text.trim();
    final devSecret = _devSecretController.text.trim();
    if (devSecret.isNotEmpty) {
      final uid = 'google_${email.hashCode.abs()}';
      _resolvedJwt = authService.createDevHs256Jwt(
        userId: uid,
        secret: devSecret,
        email: email,
      );
      _resolvedUserId = uid;
      _authProvider = 'google';
      setState(() => _step = 1);
      return;
    }

    setState(() {
      _showAdvancedAuth = true;
      _errorText =
          'To authenticate against the FastAPI JWT middleware, paste a Bearer JWT or enter your local Dev JWT Secret below.';
    });
  }

  Future<void> _pickDob() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _selectedDob,
      firstDate: DateTime(1920),
      lastDate: DateTime.now(),
    );
    if (picked != null) {
      setState(() => _selectedDob = picked);
    }
  }

  Future<void> _pickTob() async {
    final picked = await showTimePicker(
      context: context,
      initialTime: _selectedTob,
    );
    if (picked != null) {
      setState(() => _selectedTob = picked);
    }
  }

  Future<void> _completeOnboarding() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    if (_selectedPlace == null) {
      setState(() => _errorText = 'Please search and select your birth place from the suggestions.');
      return;
    }

    setState(() {
      _isSubmitting = true;
      _errorText = null;
    });

    final dobIso =
        '${_selectedDob.year.toString().padLeft(4, '0')}-${_selectedDob.month.toString().padLeft(2, '0')}-${_selectedDob.day.toString().padLeft(2, '0')}';
    final tobIso =
        '${_selectedTob.hour.toString().padLeft(2, '0')}:${_selectedTob.minute.toString().padLeft(2, '0')}:00';

    final place = _selectedPlace!;
    final birthDetails = BirthDetails(
      dateOfBirth: dobIso,
      timeOfBirth: tobIso,
      latitude: place.latitude,
      longitude: place.longitude,
      placeName: place.displayName,
      timezoneOffset: place.estimatedTimezoneOffset,
    );

    final session = UserSession(
      userId: _resolvedUserId ?? 'seeker_1',
      name: _nameController.text.trim(),
      authProvider: _authProvider,
      jwtToken: _resolvedJwt ?? '',
      apiBaseUrl: _apiBaseUrlController.text.trim().isEmpty
          ? AppConfig.defaultApiBaseUrl
          : _apiBaseUrlController.text.trim().replaceAll(RegExp(r'/$'), ''),
      phoneOrEmail: _phoneController.text.trim().isNotEmpty
          ? _phoneController.text.trim()
          : _emailController.text.trim(),
      birthDetails: birthDetails,
    );

    await ref.read(sessionProvider.notifier).saveSession(session);
    if (mounted) {
      setState(() => _isSubmitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 500),
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Row(
                        children: [
                          Container(
                            width: 44,
                            height: 44,
                            decoration: BoxDecoration(
                              gradient: const LinearGradient(
                                colors: [AppTheme.saffron, AppTheme.sacredGold],
                              ),
                              borderRadius: BorderRadius.circular(14),
                            ),
                            child: const Icon(Icons.auto_awesome, color: Colors.white),
                          ),
                          const SizedBox(width: 12),
                          Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Jyotish Mitra',
                                style: theme.textTheme.titleLarge?.copyWith(
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                              Text(
                                'Your calm Vedic guide',
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: isDark ? AppTheme.nightMutedText : AppTheme.mutedUmber,
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                      IconButton(
                        tooltip: 'Toggle theme',
                        onPressed: () => ref.read(themeModeProvider.notifier).toggle(),
                        icon: Icon(isDark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
                      ),
                    ],
                  ),
                  const SizedBox(height: 24),
                  _StepIndicator(currentStep: _step),
                  const SizedBox(height: 20),
                  if (_errorText != null) ...[
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: theme.colorScheme.errorContainer,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Text(
                        _errorText!,
                        style: TextStyle(color: theme.colorScheme.onErrorContainer, fontSize: 13),
                      ),
                    ),
                    const SizedBox(height: 16),
                  ],
                  if (_step == 0) _buildLoginCard(theme) else _buildBirthDetailsCard(theme),
                  const SizedBox(height: 14),
                  Text(
                    'For spiritual reflection & entertainment purposes only. Not medical, legal, or financial advice.',
                    textAlign: TextAlign.center,
                    style: theme.textTheme.labelSmall,
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildLoginCard(ThemeData theme) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              'Namaste. Sign in to begin',
              style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 6),
            Text(
              'Your Janam Kundli, daily Panchang, and remedies stay safely linked to your account.',
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.textTheme.bodySmall?.color,
              ),
            ),
            const SizedBox(height: 20),
            OutlinedButton.icon(
              key: const Key('google_signin_btn'),
              onPressed: _handleGoogleSignIn,
              style: OutlinedButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 14),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
              ),
              icon: const Icon(Icons.g_mobiledata, size: 28),
              label: const Text('Continue with Google'),
            ),
            const SizedBox(height: 16),
            Row(
              children: [
                const Expanded(child: Divider()),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  child: Text('OR PHONE', style: theme.textTheme.labelSmall),
                ),
                const Expanded(child: Divider()),
              ],
            ),
            const SizedBox(height: 16),
            TextField(
              key: const Key('phone_input'),
              controller: _phoneController,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(
                labelText: 'Phone Number',
                hintText: '+91 98765 43210',
                prefixIcon: Icon(Icons.phone_outlined),
              ),
            ),
            if (_otpSent) ...[
              const SizedBox(height: 12),
              TextField(
                key: const Key('otp_input'),
                controller: _otpController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'OTP Code',
                  hintText: '6-digit verification code',
                  prefixIcon: Icon(Icons.lock_outline),
                ),
              ),
            ],
            const SizedBox(height: 16),
            FilledButton(
              key: const Key('phone_continue_btn'),
              onPressed: _handlePhoneSignIn,
              style: FilledButton.styleFrom(
                backgroundColor: AppTheme.saffron,
                padding: const EdgeInsets.symmetric(vertical: 15),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
              ),
              child: Text(_otpSent ? 'Verify OTP & Continue' : 'Continue with Phone'),
            ),
            const SizedBox(height: 14),
            TextButton.icon(
              onPressed: () => setState(() => _showAdvancedAuth = !_showAdvancedAuth),
              icon: Icon(_showAdvancedAuth ? Icons.expand_less : Icons.tune, size: 18),
              label: const Text('Server & JWT Token Settings'),
            ),
            if (_showAdvancedAuth) ...[
              const SizedBox(height: 8),
              TextField(
                controller: _apiBaseUrlController,
                decoration: const InputDecoration(
                  labelText: 'FastAPI Backend URL',
                  hintText: 'http://127.0.0.1:8000',
                ),
              ),
              const SizedBox(height: 10),
              TextField(
                key: const Key('jwt_token_input'),
                controller: _jwtController,
                decoration: const InputDecoration(
                  labelText: 'Bearer JWT (Supabase / Firebase)',
                  hintText: 'eyJhbGciOi...',
                ),
              ),
              const SizedBox(height: 10),
              TextField(
                key: const Key('dev_secret_input'),
                controller: _devSecretController,
                obscureText: true,
                decoration: const InputDecoration(
                  labelText: 'Or Local Dev JWT Secret (HS256)',
                  hintText: 'Matches SUPABASE_JWT_SECRET / JWT_SECRET in backend .env',
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildBirthDetailsCard(ThemeData theme) {
    final dobLabel =
        '${_selectedDob.day.toString().padLeft(2, '0')}/${_selectedDob.month.toString().padLeft(2, '0')}/${_selectedDob.year}';
    final tobLabel = _selectedTob.format(context);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  IconButton(
                    onPressed: () => setState(() => _step = 0),
                    icon: const Icon(Icons.arrow_back),
                  ),
                  Expanded(
                    child: Text(
                      'Your Birth Details',
                      style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Text(
                'Exact date, time, and birthplace ensure accurate Lagna, Nakshatra, and Dasha calculations.',
                style: theme.textTheme.bodySmall,
              ),
              const SizedBox(height: 18),
              TextFormField(
                key: const Key('name_input'),
                controller: _nameController,
                decoration: const InputDecoration(
                  labelText: 'Full Name',
                  hintText: 'e.g. Aarav Sharma',
                  prefixIcon: Icon(Icons.person_outline),
                ),
                validator: (val) =>
                    (val == null || val.trim().isEmpty) ? 'Please enter your name' : null,
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: InkWell(
                      onTap: _pickDob,
                      borderRadius: BorderRadius.circular(14),
                      child: InputDecorator(
                        decoration: const InputDecoration(
                          labelText: 'Date of Birth',
                          prefixIcon: Icon(Icons.calendar_today_outlined),
                        ),
                        child: Text(dobLabel),
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: InkWell(
                      onTap: _pickTob,
                      borderRadius: BorderRadius.circular(14),
                      child: InputDecorator(
                        decoration: const InputDecoration(
                          labelText: 'Time of Birth',
                          prefixIcon: Icon(Icons.schedule_outlined),
                        ),
                        child: Text(tobLabel),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              TextField(
                key: const Key('birth_place_input'),
                controller: _placeController,
                onChanged: _onPlaceQueryChanged,
                decoration: InputDecoration(
                  labelText: 'Birth Place (OpenStreetMap Search)',
                  hintText: 'Type city, e.g. Jaipur, Delhi, Mumbai',
                  prefixIcon: const Icon(Icons.location_on_outlined),
                  suffixIcon: _isSearchingPlace
                      ? const Padding(
                          padding: EdgeInsets.all(12),
                          child: SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          ),
                        )
                      : null,
                ),
              ),
              if (_placeSuggestions.isNotEmpty) ...[
                const SizedBox(height: 8),
                Material(
                  color: theme.colorScheme.surface,
                  clipBehavior: Clip.antiAlias,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(14),
                    side: BorderSide(color: AppTheme.sacredGold.withValues(alpha: 0.35)),
                  ),
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxHeight: 200),
                    child: ListView.separated(
                      shrinkWrap: true,
                      itemCount: _placeSuggestions.length,
                      separatorBuilder: (_, __) => const Divider(height: 1),
                      itemBuilder: (context, index) {
                        final place = _placeSuggestions[index];
                        return ListTile(
                          dense: true,
                          leading: const Icon(Icons.place_outlined, color: AppTheme.saffron),
                          title: Text(
                            place.displayName,
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(fontSize: 13),
                          ),
                          subtitle: Text(
                            'Lat: ${place.latitude.toStringAsFixed(4)}, Lon: ${place.longitude.toStringAsFixed(4)}',
                            style: const TextStyle(fontSize: 11),
                          ),
                          onTap: () {
                            setState(() {
                              _selectedPlace = place;
                              _placeController.text = place.displayName;
                              _placeSuggestions = const [];
                              _errorText = null;
                            });
                          },
                        );
                      },
                    ),
                  ),
                ),
              ],
              if (_selectedPlace != null) ...[
                const SizedBox(height: 10),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  decoration: BoxDecoration(
                    color: AppTheme.saffron.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.check_circle_outline, size: 18, color: AppTheme.saffron),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Coordinates: ${_selectedPlace!.latitude.toStringAsFixed(4)}, '
                          '${_selectedPlace!.longitude.toStringAsFixed(4)} '
                          '(UTC${_selectedPlace!.estimatedTimezoneOffset >= 0 ? '+' : ''}'
                          '${_selectedPlace!.estimatedTimezoneOffset})',
                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
              const SizedBox(height: 22),
              FilledButton.icon(
                key: const Key('complete_onboarding_btn'),
                onPressed: _isSubmitting ? null : _completeOnboarding,
                style: FilledButton.styleFrom(
                  backgroundColor: AppTheme.saffron,
                  padding: const EdgeInsets.symmetric(vertical: 16),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                ),
                icon: _isSubmitting
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                      )
                    : const Icon(Icons.auto_awesome),
                label: Text(_isSubmitting ? 'Preparing Kundli...' : 'Generate My Kundli & Enter'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _StepIndicator extends StatelessWidget {
  const _StepIndicator({required this.currentStep});

  final int currentStep;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        _pill('1. Sign In', active: currentStep == 0, done: currentStep > 0),
        const SizedBox(width: 8),
        const Expanded(child: Divider()),
        const SizedBox(width: 8),
        _pill('2. Birth Chart', active: currentStep == 1, done: false),
      ],
    );
  }

  Widget _pill(String label, {required bool active, required bool done}) {
    final color = active || done ? AppTheme.saffron : Colors.grey;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: active ? 0.16 : 0.08),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: color.withValues(alpha: 0.4)),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 12,
          fontWeight: active ? FontWeight.w700 : FontWeight.w500,
          color: color,
        ),
      ),
    );
  }
}
