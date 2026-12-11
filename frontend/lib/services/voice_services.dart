import 'dart:async';
import 'dart:io';

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/foundation.dart';
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

/// Recorded microphone clip bytes and MIME type.
class RecordedAudioClip {
  const RecordedAudioClip({
    required this.bytes,
    required this.mimeType,
    required this.filename,
  });

  final Uint8List bytes;
  final String mimeType;
  final String filename;
}

/// Abstraction for cross-platform microphone audio recording.
abstract class VoiceRecorderService {
  Future<bool> hasPermission();
  Future<void> startRecording();
  Future<RecordedAudioClip?> stopRecording();
  Future<void> dispose();
}

class RecordVoiceRecorderService implements VoiceRecorderService {
  final AudioRecorder _recorder = AudioRecorder();
  String? _activePath;

  @override
  Future<bool> hasPermission() => _recorder.hasPermission();

  @override
  Future<void> startRecording() async {
    if (kIsWeb) {
      await _recorder.start(const RecordConfig(encoder: AudioEncoder.opus), path: '');
      return;
    }
    final dir = await getTemporaryDirectory();
    final path =
        '${dir.path}${Platform.pathSeparator}jyotish_voice_${DateTime.now().millisecondsSinceEpoch}.m4a';
    _activePath = path;
    await _recorder.start(
      const RecordConfig(encoder: AudioEncoder.aacLc, bitRate: 96000, sampleRate: 16000),
      path: path,
    );
  }

  @override
  Future<RecordedAudioClip?> stopRecording() async {
    final stoppedPath = await _recorder.stop();
    final targetPath = stoppedPath ?? _activePath;
    _activePath = null;
    if (targetPath == null || targetPath.isEmpty) return null;

    if (kIsWeb) {
      return null;
    }
    final file = File(targetPath);
    if (!await file.exists()) return null;
    final bytes = await file.readAsBytes();
    if (bytes.isEmpty) return null;
    return RecordedAudioClip(
      bytes: bytes,
      mimeType: 'audio/mp4',
      filename: 'voice_query.m4a',
    );
  }

  @override
  Future<void> dispose() => _recorder.dispose();
}

/// Abstraction for playing synthesized TTS audio and exposing playback position for lip-sync.
abstract class VoicePlayerService {
  Stream<Duration> get positionStream;
  Stream<void> get completeStream;
  Future<void> playBytes(Uint8List bytes, {String mimeType = 'audio/mpeg'});
  Future<void> stop();
  Future<void> dispose();
}

class AudioPlayersVoicePlayerService implements VoicePlayerService {
  final AudioPlayer _player = AudioPlayer();

  @override
  Stream<Duration> get positionStream => _player.onPositionChanged;

  @override
  Stream<void> get completeStream => _player.onPlayerComplete;

  @override
  Future<void> playBytes(Uint8List bytes, {String mimeType = 'audio/mpeg'}) async {
    await _player.stop();
    await _player.play(BytesSource(bytes, mimeType: mimeType));
  }

  @override
  Future<void> stop() => _player.stop();

  @override
  Future<void> dispose() => _player.dispose();
}
