// AI Interview Assistant - Audio and Speech Engine

class AudioEngine {
    constructor() {
        // Speech Recognition Setup
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        this.recognition = SpeechRecognition ? new SpeechRecognition() : null;
        if (this.recognition) {
            this.recognition.continuous = true;
            this.recognition.interimResults = true;
            this.recognition.lang = 'en-US';
        }

        // Speech Synthesis Setup
        this.synth = window.speechSynthesis;
        this.voice = null;
        this.loadVoice();
        if (this.synth && this.synth.onvoiceschanged !== undefined) {
            this.synth.onvoiceschanged = () => this.loadVoice();
        }

        // Web Audio API Visualizer Setup
        this.audioCtx = null;
        this.analyser = null;
        this.source = null;
        this.stream = null;
        this.animationFrameId = null;
        this.waveformCanvas = null;
        this.waveformCtx = null;
        
        // State indicators
        this.isRecording = false;
        this.isPaused = false;
        this.finalTranscript = "";
        
        // Callbacks
        this.onTranscriptUpdate = null; // (text)
        this.onStatusChange = null;     // (statusText, isRecording)
        this.onAiSpeakingChange = null; // (isSpeaking)
    }

    loadVoice() {
        if (!this.synth) return;
        const voices = this.synth.getVoices();
        // Look for Google US English or standard premium English voices
        this.voice = voices.find(v => v.lang === 'en-US' && v.name.includes('Google')) ||
                     voices.find(v => v.lang === 'en-US') ||
                     voices.find(v => v.lang.startsWith('en')) ||
                     voices[0];
    }

    setupVisualizer(canvasId) {
        this.waveformCanvas = document.getElementById(canvasId);
        if (this.waveformCanvas) {
            this.waveformCtx = this.waveformCanvas.getContext('2d');
            this.drawStaticWaveform();
        }
    }

    // --- Speech-to-Text (STT) Methods ---
    startRecording() {
        if (!this.recognition) {
            this.triggerStatus("Speech recognition not supported in this browser.", false);
            return;
        }
        if (this.isRecording) return;

        // Cancel any active TTS speech so they don't talk over each other
        this.stopSpeaking();

        this.finalTranscript = "";
        this.isRecording = true;
        this.isPaused = false;
        this.triggerStatus("Listening...", true);

        // Configure recognition event handlers
        this.recognition.onstart = () => {
            this.startMicStream();
        };

        this.recognition.onresult = (event) => {
            if (this.isPaused) return;
            let interimTranscript = "";
            for (let i = event.resultIndex; i < event.results.length; ++i) {
                if (event.results[i].isFinal) {
                    this.finalTranscript += event.results[i][0].transcript + " ";
                } else {
                    interimTranscript += event.results[i][0].transcript;
                }
            }
            const fullTranscript = this.finalTranscript + interimTranscript;
            if (this.onTranscriptUpdate) {
                this.onTranscriptUpdate(fullTranscript);
            }
        };

        this.recognition.onerror = (event) => {
            console.error("Speech recognition error:", event.error);
            if (event.error === 'no-speech') {
                this.triggerStatus("No speech detected. Try again.", false);
            } else {
                this.triggerStatus(`Mic error: ${event.error}`, false);
            }
            this.stopRecording();
        };

        this.recognition.onend = () => {
            if (this.isRecording && !this.isPaused) {
                // If it ended naturally but we are still in recording state and not paused, restart it (continuous fallback)
                try {
                    this.recognition.start();
                } catch (e) {
                    this.stopRecording();
                }
            }
        };

        try {
            this.recognition.start();
        } catch (e) {
            console.error("Error starting recognition:", e);
            this.stopRecording();
        }
    }

    stopRecording() {
        if (!this.isRecording) return;
        this.isRecording = false;
        this.isPaused = false;
        this.triggerStatus("Mic is Off", false);

        if (this.recognition) {
            this.recognition.onstart = null;
            this.recognition.onresult = null;
            this.recognition.onerror = null;
            this.recognition.onend = null;
            try {
                this.recognition.stop();
            } catch (e) {}
        }

        this.stopMicStream();
    }

    pauseRecording() {
        if (!this.isRecording || this.isPaused) return;
        this.isPaused = true;
        this.triggerStatus("Recording Paused", false);
        try {
            this.recognition.stop();
        } catch (e) {}
        this.stopMicStream();
    }

    resumeRecording() {
        if (!this.isRecording || !this.isPaused) return;
        this.isPaused = false;
        this.triggerStatus("Listening...", true);
        try {
            this.recognition.start();
        } catch (e) {
            console.error("Error resuming recognition:", e);
        }
    }

    pauseSpeaking() {
        if (this.synth && this.synth.speaking && !this.synth.paused) {
            this.synth.pause();
            if (this.onAiSpeakingChange) this.onAiSpeakingChange(false);
            this.stopAiWaveSim();
        }
    }

    resumeSpeaking() {
        if (this.synth && this.synth.paused) {
            if (this.onAiSpeakingChange) this.onAiSpeakingChange(true);
            this.startAiWaveSim();
            this.synth.resume();
        }
    }

    triggerStatus(statusText, isRecording) {
        if (this.onStatusChange) {
            this.onStatusChange(statusText, isRecording);
        }
    }

    // --- Text-to-Speech (TTS) Methods ---
    speakText(text, callbackOnStart, callbackOnEnd) {
        if (!this.synth) return;
        
        // Stop any active speak
        this.stopSpeaking();

        // Standard cleanups
        const cleanText = text.replace(/[*#`_\-]/g, '').trim();

        const utterance = new SpeechSynthesisUtterance(cleanText);
        if (this.voice) {
            utterance.voice = this.voice;
        }
        utterance.rate = 1.0; // normal rate

        utterance.onstart = () => {
            if (this.onAiSpeakingChange) this.onAiSpeakingChange(true);
            this.startAiWaveSim();
            if (callbackOnStart) callbackOnStart();
        };

        utterance.onend = () => {
            if (this.onAiSpeakingChange) this.onAiSpeakingChange(false);
            this.stopAiWaveSim();
            if (callbackOnEnd) callbackOnEnd();
        };

        utterance.onerror = (e) => {
            console.error("TTS SpeechSynthesis error:", e);
            if (this.onAiSpeakingChange) this.onAiSpeakingChange(false);
            this.stopAiWaveSim();
            if (callbackOnEnd) callbackOnEnd();
        };

        this.synth.speak(utterance);
    }

    stopSpeaking() {
        if (!this.synth) return;
        if (this.synth.speaking) {
            this.synth.cancel();
        }
        if (this.onAiSpeakingChange) this.onAiSpeakingChange(false);
        this.stopAiWaveSim();
    }

    // --- Web Audio Visualizer Drawing ---
    async startMicStream() {
        try {
            this.stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
            
            const AudioContextClass = window.AudioContext || window.webkitAudioContext;
            this.audioCtx = new AudioContextClass();
            this.analyser = this.audioCtx.createAnalyser();
            this.analyser.fftSize = 256;
            
            this.source = this.audioCtx.createMediaStreamSource(this.stream);
            this.source.connect(this.analyser);
            
            this.drawMicWaveform();
        } catch (err) {
            console.error("Could not access microphone for visualization:", err);
            this.drawStaticWaveform();
        }
    }

    stopMicStream() {
        if (this.animationFrameId) {
            cancelAnimationFrame(this.animationFrameId);
            this.animationFrameId = null;
        }
        if (this.source) {
            this.source.disconnect();
            this.source = null;
        }
        if (this.audioCtx) {
            this.audioCtx.close();
            this.audioCtx = null;
        }
        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
            this.stream = null;
        }
        this.drawStaticWaveform();
    }

    drawStaticWaveform() {
        if (!this.waveformCtx || !this.waveformCanvas) return;
        const width = this.waveformCanvas.width;
        const height = this.waveformCanvas.height;
        
        this.waveformCtx.clearRect(0, 0, width, height);
        this.waveformCtx.beginPath();
        this.waveformCtx.moveTo(0, height / 2);
        this.waveformCtx.lineTo(width, height / 2);
        this.waveformCtx.strokeStyle = 'rgba(255, 255, 255, 0.08)';
        this.waveformCtx.lineWidth = 2;
        this.waveformCtx.stroke();
    }

    drawMicWaveform() {
        if (!this.waveformCtx || !this.waveformCanvas) return;
        
        const width = this.waveformCanvas.width;
        const height = this.waveformCanvas.height;
        const bufferLength = this.analyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);

        const draw = () => {
            if (!this.isRecording) return;
            
            this.animationFrameId = requestAnimationFrame(draw);
            this.analyser.getByteTimeDomainData(dataArray);

            this.waveformCtx.fillStyle = 'rgba(13, 16, 26, 0.4)'; // trails
            this.waveformCtx.fillRect(0, 0, width, height);
            
            this.waveformCtx.lineWidth = 3;
            // Draw gradient cyan/purple waveform
            const gradient = this.waveformCtx.createLinearGradient(0, 0, width, 0);
            gradient.addColorStop(0, '#00f2fe');
            gradient.addColorStop(0.5, '#8a2be2');
            gradient.addColorStop(1, '#00f2fe');
            
            this.waveformCtx.strokeStyle = gradient;
            this.waveformCtx.beginPath();

            const sliceWidth = width * 1.0 / bufferLength;
            let x = 0;

            for (let i = 0; i < bufferLength; i++) {
                const v = dataArray[i] / 128.0; // range 0..2
                const y = v * height / 2.0;

                if (i === 0) {
                    this.waveformCtx.moveTo(x, y);
                } else {
                    this.waveformCtx.lineTo(x, y);
                }

                x += sliceWidth;
            }

            this.waveformCtx.lineTo(width, height / 2);
            this.waveformCtx.stroke();
        };

        draw();
    }

    // --- AI Speaking Animation Simulation ---
    startAiWaveSim() {
        if (!this.waveformCtx || !this.waveformCanvas) return;
        if (this.animationFrameId) cancelAnimationFrame(this.animationFrameId);

        const width = this.waveformCanvas.width;
        const height = this.waveformCanvas.height;
        let phase = 0;

        const draw = () => {
            this.animationFrameId = requestAnimationFrame(draw);
            this.waveformCtx.fillStyle = 'rgba(13, 16, 26, 0.4)';
            this.waveformCtx.fillRect(0, 0, width, height);

            this.waveformCtx.lineWidth = 2.5;
            this.waveformCtx.strokeStyle = '#8a2be2'; // purple for AI speaking

            this.waveformCtx.beginPath();
            
            // Draw a compound moving sine wave to look like complex voice activity
            for (let x = 0; x < width; x++) {
                const angle1 = (x / 40) + phase;
                const angle2 = (x / 20) - phase * 1.5;
                const amp1 = 15 * Math.sin(phase * 0.5); // pulsating height
                const amp2 = 6 * Math.cos(phase * 0.2);
                
                const y = (height / 2) + Math.sin(angle1) * amp1 + Math.sin(angle2) * amp2;
                
                if (x === 0) {
                    this.waveformCtx.moveTo(x, y);
                } else {
                    this.waveformCtx.lineTo(x, y);
                }
            }
            
            this.waveformCtx.stroke();
            phase += 0.12;
        };

        draw();
    }

    stopAiWaveSim() {
        if (this.synth && !this.synth.speaking && !this.isRecording) {
            if (this.animationFrameId) {
                cancelAnimationFrame(this.animationFrameId);
                this.animationFrameId = null;
            }
            this.drawStaticWaveform();
        }
    }
    /**
     * Samples the microphone input for 1.5 seconds to measure ambient noise.
     * Computes the Root Mean Square (RMS) of audio signals and maps to a 0-100 score.
     */
    measureAmbientNoise(onSample) {
        return new Promise(async (resolve) => {
            const AudioContextClass = window.AudioContext || window.webkitAudioContext;
            let ctx;
            try {
                ctx = new AudioContextClass();
            } catch (e) {
                console.error("Could not create AudioContext:", e);
                resolve({ value: -1, category: "Noisy", status: "Initialization Error" });
                return;
            }

            try {
                const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
                const analyser = ctx.createAnalyser();
                analyser.fftSize = 512;
                const source = ctx.createMediaStreamSource(stream);
                source.connect(analyser);
                
                const dataArray = new Uint8Array(analyser.frequencyBinCount);
                let samplesCount = 0;
                let sumVal = 0;

                const interval = setInterval(() => {
                    analyser.getByteTimeDomainData(dataArray);
                    let sumSquares = 0;
                    for (let i = 0; i < dataArray.length; i++) {
                        const sample = (dataArray[i] - 128) / 128.0; // normalize
                        sumSquares += sample * sample;
                    }
                    const rms = Math.sqrt(sumSquares / dataArray.length);
                    // Scale RMS to a 0-100 range. Silent room RMS is typically <0.02.
                    const noiseLevel = Math.min(100, Math.round(rms * 450));
                    sumVal += noiseLevel;
                    samplesCount++;
                    
                    if (onSample) {
                        onSample(noiseLevel);
                    }
                    
                    if (samplesCount >= 15) { // 1.5s total duration
                        clearInterval(interval);
                        source.disconnect();
                        ctx.close();
                        stream.getTracks().forEach(track => track.stop());
                        
                        const avgNoise = Math.round(sumVal / samplesCount);
                        let category = "Quiet";
                        if (avgNoise >= 50) {
                            category = "Noisy";
                        } else if (avgNoise >= 20) {
                            category = "Moderate";
                        }
                        
                        resolve({
                            value: avgNoise,
                            category: category,
                            status: "Success"
                        });
                    }
                }, 100);
            } catch (e) {
                console.error("Error measuring ambient noise:", e);
                if (ctx && ctx.state !== "closed") {
                    ctx.close();
                }
                resolve({ value: -1, category: "Noisy", status: "Permission Denied" });
            }
        });
    }

    detectMultipleSpeakers() {
        if (!this.analyser || !this.isRecording || this.isPaused) {
            return { multipleSpeakers: false, count: 1, confidence: 1.0 };
        }

        const bufferLength = this.analyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);
        this.analyser.getByteFrequencyData(dataArray);

        // Vocal frequency bins analysis (bin index corresponds to 44100 / fftSize = 172Hz per bin)
        // Bins 1 to 8 cover 172Hz to 1370Hz (human fundamental frequencies and first formants)
        let vocalEnergySum = 0;
        let peaksCount = 0;
        let lastValue = 0;
        let direction = 0;

        for (let i = 1; i < 8; i++) {
            const val = dataArray[i];
            vocalEnergySum += val;

            if (val > 45) { // Noise gate for quiet speech
                if (val > lastValue) {
                    if (direction === -1) {
                        peaksCount++;
                    }
                    direction = 1;
                } else if (val < lastValue) {
                    direction = -1;
                }
            }
            lastValue = val;
        }

        const avgEnergy = vocalEnergySum / 7;
        
        // Multi-speaker criteria: High spectral energy + multiple distinct vocal formants peaks
        const isMultiple = avgEnergy > 130 && peaksCount >= 2;

        return {
            multipleSpeakers: isMultiple,
            count: isMultiple ? 2 : 1,
            confidence: isMultiple ? 0.85 : 0.98
        };
    }
}

// Export a single instance
window.AudioEngineInstance = new AudioEngine();
