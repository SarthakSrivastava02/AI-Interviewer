// AI Interview Assistant - Video and Camera Engine

class VideoEngine {
    constructor() {
        this.stream = null;
        this.videoElement = null;
        this.canvasElement = document.createElement("canvas");
        this.canvasCtx = this.canvasElement.getContext("2d");
        this.faceDetection = null;
        this.latestDetections = [];
        this.isProcessing = false;
        this.cocoModel = null;
        this.latestObjects = [];
    }

    initFaceDetection() {
        if (this.faceDetection) return;

        if (typeof window.FaceDetection === "undefined") {
            console.error("MediaPipe FaceDetection is not defined. Ensure CDN scripts are loaded correctly.");
            return;
        }

        try {
            this.faceDetection = new window.FaceDetection({
                locateFile: (file) => {
                    return `https://cdn.jsdelivr.net/npm/@mediapipe/face_detection/${file}`;
                }
            });

            this.faceDetection.setOptions({
                model: 'short',
                minDetectionConfidence: 0.5
            });

            this.latestDetections = [];

            this.faceDetection.onResults((results) => {
                this.latestDetections = results.detections || [];
            });
            console.log("[VideoEngine] MediaPipe FaceDetection initialized successfully.");
        } catch (err) {
            console.error("Failed to initialize MediaPipe FaceDetection:", err);
        }
    }

    async initObjectDetection() {
        if (this.cocoModel) return;

        if (typeof window.cocoSsd === "undefined") {
            console.warn("[VideoEngine] COCO-SSD library not loaded from CDN.");
            return;
        }

        try {
            console.log("[VideoEngine] Loading COCO-SSD model...");
            this.cocoModel = await window.cocoSsd.load();
            console.log("[VideoEngine] COCO-SSD model loaded successfully.");
        } catch (err) {
            console.error("[VideoEngine] Failed to load COCO-SSD:", err);
        }
    }

    getProhibitedDevices() {
        // Devices that are prohibited during high-security interview
        const prohibited = ["cell phone", "laptop", "tv", "headphones", "watch", "camera"];
        const detected = [];
        this.latestObjects.forEach(obj => {
            if (prohibited.includes(obj.class) && obj.score >= 0.5) {
                detected.push({
                    type: obj.class,
                    confidence: obj.score
                });
            }
        });
        return detected;
    }

    async processVideoFrame() {
        if (!this.stream || !this.videoElement || !this.isProcessing) {
            return;
        }

        if (this.videoElement.readyState >= 2) {
            // 1. Face detection
            if (this.faceDetection) {
                try {
                    await this.faceDetection.send({ image: this.videoElement });
                } catch (err) {
                    console.error("Error processing frame with MediaPipe:", err);
                }
            }

            // 2. Prohibited object detection
            if (this.cocoModel) {
                try {
                    const predictions = await this.cocoModel.detect(this.videoElement);
                    this.latestObjects = predictions || [];
                } catch (err) {
                    console.error("Error running COCO-SSD detection:", err);
                }
            }
        }

        if (this.isProcessing) {
            requestAnimationFrame(() => this.processVideoFrame());
        }
    }

    async startWebcam(videoElementId) {
        this.videoElement = document.getElementById(videoElementId);
        if (!this.videoElement) {
            console.error(`Video element with ID ${videoElementId} not found.`);
            return false;
        }

        try {
            // Request video permission only (audio is handled separately by Speech Engine)
            this.stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 640 },
                    height: { ideal: 480 },
                    facingMode: "user"
                },
                audio: false
            });
            
            this.videoElement.srcObject = this.stream;
            // Play video
            await this.videoElement.play();

            // Initialize and start MediaPipe processing loop
            this.initFaceDetection();
            this.initObjectDetection().then(() => {
                console.log("[VideoEngine] Object detection engine loaded in background.");
            });

            this.isProcessing = true;
            this.processVideoFrame();

            return true;
        } catch (err) {
            console.error("Error accessing webcam:", err);
            return false;
        }
    }

    stopWebcam() {
        this.isProcessing = false;
        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
            this.stream = null;
        }
        if (this.videoElement) {
            this.videoElement.srcObject = null;
            this.videoElement = null;
        }
        this.latestDetections = [];
        this.latestObjects = [];
    }

    /**
     * Captures a frame from the live webcam and calculates the average lighting.
     * Uses the standard Luma standard formula (Y = 0.299R + 0.587G + 0.114B).
     */
    getLightingStatus() {
        if (!this.videoElement || !this.stream) {
            return { status: "No Camera Stream", value: 0 };
        }

        const width = this.videoElement.videoWidth || 640;
        const height = this.videoElement.videoHeight || 480;
        
        this.canvasElement.width = width;
        this.canvasElement.height = height;
        
        // Draw current video frame onto canvas
        this.canvasCtx.drawImage(this.videoElement, 0, 0, width, height);
        
        // Extract pixel data
        let imgData;
        try {
            imgData = this.canvasCtx.getImageData(0, 0, width, height);
        } catch (e) {
            console.error("Canvas read error:", e);
            return { status: "Permission Error", value: 0 };
        }
        
        const data = imgData.data;
        let totalLuma = 0;
        const totalPixels = data.length / 4;
        
        // Sample every 4th pixel to speed up calculation
        const step = 4;
        let sampledCount = 0;

        for (let i = 0; i < data.length; i += 4 * step) {
            const r = data[i];
            const g = data[i + 1];
            const b = data[i + 2];
            
            // Standard luma brightness formula
            const luma = 0.299 * r + 0.587 * g + 0.114 * b;
            totalLuma += luma;
            sampledCount++;
        }
        
        const avgBrightness = Math.round(totalLuma / sampledCount);

        let status = "Good";
        if (avgBrightness < 50) {
            status = "Poor";
        } else if (avgBrightness < 100) {
            status = "Fair";
        } else if (avgBrightness < 180) {
            status = "Good";
        } else {
            status = "Excellent";
        }

        return {
            status: status,
            value: avgBrightness
        };
    }

    /**
     * Analyzes face presence using MediaPipe detections.
     */
    analyzeFacePresence() {
        if (!this.videoElement || !this.stream) {
            return {
                detected: false,
                centered: false,
                sizeOk: false,
                skinPercentage: 0,
                status: "No Camera Stream"
            };
        }

        const faceCount = this.latestDetections ? this.latestDetections.length : 0;
        if (faceCount === 0) {
            return {
                detected: false,
                centered: false,
                sizeOk: false,
                skinPercentage: 0,
                status: "No Face Detected"
            };
        } else if (faceCount > 1) {
            return {
                detected: false,
                centered: false,
                sizeOk: false,
                skinPercentage: 0,
                status: "Multiple Faces Detected"
            };
        }

        const face = this.latestDetections[0];
        const box = face.boundingBox;
        if (!box) {
            return {
                detected: false,
                centered: false,
                sizeOk: false,
                skinPercentage: 0,
                status: "No Face Detected"
            };
        }

        const xCenter = box.xmin + box.width / 2;
        const deviation = Math.abs(xCenter - 0.5);
        const centered = deviation <= 0.15;

        let sizeOk = true;
        let status = "Optimal";
        if (box.width > 0.48) {
            status = "Too Close";
            sizeOk = false;
        } else if (box.width < 0.22) {
            status = "Too Far Away";
            sizeOk = false;
        } else {
            status = centered ? "Optimal" : "Not Centered";
        }

        const landmarks = face.landmarks || [];
        const eyesVisible = landmarks[0] && landmarks[1];
        const mouthVisible = landmarks[3];
        if (!eyesVisible || !mouthVisible) {
            status = "Face Obstructed";
        }

        const skinPercentage = Math.round(box.width * 100);

        return {
            detected: true,
            centered,
            sizeOk,
            skinPercentage,
            status
        };
    }

    validateFaceMetrics() {
        if (!this.videoElement || !this.stream) {
            return {
                faceCount: 0,
                status: "No Camera Stream",
                centered: false,
                distance: "N/A"
            };
        }

        const faceCount = this.latestDetections ? this.latestDetections.length : 0;
        if (faceCount === 0) {
            return {
                faceCount: 0,
                status: "No Face Detected",
                centered: false,
                distance: "N/A"
            };
        } else if (faceCount > 1) {
            return {
                faceCount,
                status: "Multiple Faces Detected",
                centered: false,
                distance: "N/A"
            };
        }

        const face = this.latestDetections[0];
        const box = face.boundingBox;
        if (!box) {
            return {
                faceCount: 0,
                status: "No Face Detected",
                centered: false,
                distance: "N/A"
            };
        }

        const xCenter = box.xmin + box.width / 2;
        const deviation = Math.abs(xCenter - 0.5);
        const centered = deviation <= 0.15;

        let distance = "Optimal";
        if (box.width > 0.48) {
            distance = "Too Close";
        } else if (box.width < 0.22) {
            distance = "Too Far Away";
        }

        let status = "Optimal";
        if (!centered) {
            status = "Not Centered";
        } else if (distance !== "Optimal") {
            status = distance;
        }

        return {
            faceCount: 1,
            status,
            centered,
            distance,
            xCenter,
            width: box.width
        };
    }


    /**
     * Captures the current webcam frame as a JPEG blob.
     * Used to send to the backend for Multimodal AI evaluation.
     */
    captureFrameBlob() {
        return new Promise((resolve) => {
            if (!this.videoElement || !this.stream) {
                resolve(null);
                return;
            }

            const width = this.videoElement.videoWidth || 640;
            const height = this.videoElement.videoHeight || 480;

            this.canvasElement.width = width;
            this.canvasElement.height = height;
            
            // Draw current webcam state
            this.canvasCtx.drawImage(this.videoElement, 0, 0, width, height);
            
            // Convert canvas to JPEG blob
            this.canvasElement.toBlob((blob) => {
                resolve(blob);
            }, "image/jpeg", 0.85); // 85% compression quality
        });
    }
}

// Export a single instance
window.VideoEngineInstance = new VideoEngine();
