import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

import '../../models/chat_message.dart';

/// Parses a Server-Sent Events (text/event-stream) response into [SseEvent] items.
Stream<SseEvent> parseSseByteStream(Stream<List<int>> byteStream) async* {
  String currentEvent = 'message';
  final dataLines = <String>[];

  final lines = byteStream
      .map((bytes) => Uint8List.fromList(bytes))
      .cast<List<int>>()
      .transform(utf8.decoder)
      .transform(const LineSplitter());

  await for (final line in lines) {
    if (line.isEmpty) {
      if (dataLines.isNotEmpty) {
        final rawData = dataLines.join('\n');
        dataLines.clear();
        try {
          final parsed = jsonDecode(rawData);
          if (parsed is Map<String, dynamic>) {
            yield SseEvent(event: currentEvent, data: parsed);
          } else {
            yield SseEvent(event: currentEvent, data: {'raw': parsed});
          }
        } catch (_) {
          yield SseEvent(event: currentEvent, data: {'text': rawData});
        }
      }
      currentEvent = 'message';
      continue;
    }

    if (line.startsWith(':')) {
      // SSE comment / keep-alive heartbeat
      continue;
    }

    if (line.startsWith('event:')) {
      currentEvent = line.substring('event:'.length).trim();
    } else if (line.startsWith('data:')) {
      dataLines.add(line.substring('data:'.length).trimLeft());
    }
  }

  // Flush trailing event if stream ended without a final blank line
  if (dataLines.isNotEmpty) {
    final rawData = dataLines.join('\n');
    try {
      final parsed = jsonDecode(rawData);
      if (parsed is Map<String, dynamic>) {
        yield SseEvent(event: currentEvent, data: parsed);
      }
    } catch (_) {
      yield SseEvent(event: currentEvent, data: {'text': rawData});
    }
  }
}

/// Posts JSON to an SSE endpoint using Dio [ResponseType.stream] and yields parsed [SseEvent]s.
Stream<SseEvent> postSseStream({
  required Dio dio,
  required String path,
  required Map<String, dynamic> body,
  CancelToken? cancelToken,
}) async* {
  final response = await dio.post<ResponseBody>(
    path,
    data: body,
    cancelToken: cancelToken,
    options: Options(
      responseType: ResponseType.stream,
      headers: {
        'Accept': 'text/event-stream',
        'Cache-Control': 'no-cache',
      },
    ),
  );

  final stream = response.data?.stream;
  if (stream == null) {
    return;
  }

  yield* parseSseByteStream(stream);
}
