// audio_capture.swift
// ScreenCaptureKit でシステム音声をキャプチャし、raw PCM (Float32, 16kHz, mono) を stdout に出力する
// Usage: swift audio_capture.swift

import Foundation
import ScreenCaptureKit
import AVFoundation
import CoreAudio

let TARGET_SAMPLE_RATE: Double = 16000
let TARGET_CHANNELS: Int = 1

class AudioCapture: NSObject, SCStreamDelegate, SCStreamOutput {
    var stream: SCStream?
    var converter: AVAudioConverter?
    let outputBuffer = FileHandle.standardOutput
    var isRunning = true

    func start() async {
        do {
            let content = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: false)
            guard let display = content.displays.first else {
                fputs("Error: No display found\n", stderr)
                exit(1)
            }

            let config = SCStreamConfiguration()
            config.capturesAudio = true
            config.excludesCurrentProcessAudio = false
            config.sampleRate = Int(TARGET_SAMPLE_RATE)
            config.channelCount = TARGET_CHANNELS

            // 画面キャプチャは最小サイズで（音声だけ欲しい）
            config.width = 2
            config.height = 2

            let filter = SCContentFilter(display: display, excludingApplications: [], exceptingWindows: [])
            stream = SCStream(filter: filter, configuration: config, delegate: self)

            try stream?.addStreamOutput(self, type: .audio, sampleHandlerQueue: DispatchQueue.global())
            try await stream?.startCapture()

            fputs("ScreenCaptureKit: 音声キャプチャ開始\n", stderr)

            // シグナル待機
            signal(SIGINT) { _ in exit(0) }
            signal(SIGTERM) { _ in exit(0) }

            RunLoop.main.run()

        } catch {
            fputs("Error: \(error)\n", stderr)
            exit(1)
        }
    }

    func stream(_ stream: SCStream, didOutputSampleBuffer sampleBuffer: CMSampleBuffer, of type: SCStreamOutputType) {
        guard type == .audio else { return }
        guard sampleBuffer.isValid else { return }

        // CMSampleBuffer → PCM Float32 mono 16kHz → stdout
        guard let blockBuffer = sampleBuffer.dataBuffer else { return }

        var length = 0
        var dataPointer: UnsafeMutablePointer<Int8>? = nil
        guard CMBlockBufferGetDataPointer(blockBuffer, atOffset: 0,
                                          lengthAtOffsetOut: nil,
                                          totalLengthOut: &length,
                                          dataPointerOut: &dataPointer) == noErr else { return }

        guard let ptr = dataPointer else { return }
        let data = Data(bytes: ptr, count: length)
        outputBuffer.write(data)
    }

    func stream(_ stream: SCStream, didStopWithError error: Error) {
        fputs("Stream stopped: \(error)\n", stderr)
        exit(1)
    }
}

// エントリポイント
let capture = AudioCapture()
Task { await capture.start() }
RunLoop.main.run()
