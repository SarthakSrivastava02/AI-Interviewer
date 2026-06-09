// AI Interview Assistant - Core Controller

const API_BASE_URL = "http://127.0.0.1:8000";

class AppController {
    constructor() {
        // App State
        this.apiKey = localStorage.getItem("gemini_api_key") || "";
        this.currentSessionId = null;
        this.currentQuestion = null;
        this.uploadedResumeFile = null;
        this.resumeText = ""; // Cached resume text after parsing
        
        // Timer state
        this.timerInterval = null;
        this.sessionSeconds = 0;
        this.questionStartTime = null;

        // Security / Violation state
        this.isSessionPaused = false;
        this.violationsLog = [];
        this.violationsDetailsLog = [];
        this.voiceViolationsCount = 0;
        this.deviceViolationsCount = 0;
        this.faceViolationsCount = 0;
        this.integrityScore = 100.0;
        this.readinessScore = 100;
        this.securityCheckInterval = null;

        // Cache lists
        this.sessionsHistory = [];
        this.prepHistoryPlans = [];

        // Diagnostics status
        this.diagStatus = {
            camera: false,
            lighting: false,
            noise: false,
            face: false
        };

        // DOM views cache
        this.views = {
            dashboard: document.getElementById("view-dashboard"),
            setup: document.getElementById("view-setup"),
            interview: document.getElementById("view-interview"),
            report: document.getElementById("view-report"),
            prep: document.getElementById("view-prep"),
            settings: document.getElementById("view-settings")
        };
        
        this.navLinks = {
            dashboard: document.getElementById("menu-dashboard"),
            setup: document.getElementById("menu-setup"),
            prep: document.getElementById("menu-prep"),
            settings: document.getElementById("menu-settings")
        };

        this.init();
    }

    init() {
        // Init Lucide Icons
        lucide.createIcons();

        // 1. Setup Router and Navigation
        window.addEventListener("hashchange", () => this.route());
        
        // Menu Clicks
        this.navLinks.dashboard.addEventListener("click", () => this.navigateTo("dashboard"));
        this.navLinks.setup.addEventListener("click", () => this.navigateTo("setup"));
        this.navLinks.prep.addEventListener("click", () => this.navigateTo("prep"));
        this.navLinks.settings.addEventListener("click", () => this.navigateTo("settings"));
        
        // Navigation button mappings
        document.getElementById("btn-header-start").addEventListener("click", () => this.navigateTo("setup"));
        document.getElementById("btn-report-dashboard").addEventListener("click", () => this.navigateTo("dashboard"));
        document.getElementById("btn-export-pdf").addEventListener("click", () => {
            const hash = window.location.hash;
            if (hash.startsWith("#report/")) {
                const id = hash.split("/")[1];
                this.exportReportPDF(id);
            }
        });

        // 2. Setup Page Interactions
        // Custom Role triggers
        document.getElementById("select-role").addEventListener("change", (e) => {
            const customGroup = document.getElementById("group-custom-role");
            if (e.target.value === "Custom") {
                customGroup.style.display = "flex";
                document.getElementById("input-custom-role").required = true;
            } else {
                customGroup.style.display = "none";
                document.getElementById("input-custom-role").required = false;
            }
        });

        // File drop zone and pdf upload handling
        const dropZone = document.getElementById("resume-drop-zone");
        const fileInput = document.getElementById("input-resume-file");
        
        dropZone.addEventListener("click", () => fileInput.click());
        fileInput.addEventListener("change", (e) => this.handleFileSelect(e.target.files[0]));
        
        dropZone.addEventListener("dragover", (e) => {
            e.preventDefault();
            dropZone.classList.add("hover");
        });
        dropZone.addEventListener("dragleave", () => dropZone.classList.remove("hover"));
        dropZone.addEventListener("drop", (e) => {
            e.preventDefault();
            dropZone.classList.remove("hover");
            this.handleFileSelect(e.dataTransfer.files[0]);
        });

        // Diagnostics trigger
        document.getElementById("btn-run-diagnostics").addEventListener("click", () => this.runHardwareDiagnostics());

        // 3. Settings Form Interactions
        document.getElementById("input-api-key").value = this.apiKey;
        this.updateApiBadgeState();

        document.getElementById("btn-toggle-key").addEventListener("click", (e) => {
            e.preventDefault();
            const keyInput = document.getElementById("input-api-key");
            const eyeIcon = e.currentTarget.querySelector("i");
            
            if (keyInput.type === "password") {
                keyInput.type = "text";
                eyeIcon.setAttribute("data-lucide", "eye-off");
            } else {
                keyInput.type = "password";
                eyeIcon.setAttribute("data-lucide", "eye");
            }
            lucide.createIcons();
        });

        document.getElementById("btn-save-settings").addEventListener("click", () => {
            const val = document.getElementById("input-api-key").value.trim();
            this.apiKey = val;
            if (val) {
                localStorage.setItem("gemini_api_key", val);
                alert("API Configuration Saved! Multimodal AI evaluation enabled.");
            } else {
                localStorage.removeItem("gemini_api_key");
                alert("API Configuration Cleared. Operating in local mode.");
            }
            this.updateApiBadgeState();
            this.navigateTo("dashboard");
        });

        document.getElementById("btn-clear-settings").addEventListener("click", () => {
            this.apiKey = "";
            document.getElementById("input-api-key").value = "";
            localStorage.removeItem("gemini_api_key");
            this.updateApiBadgeState();
            alert("Settings reset to local offline mode.");
        });

        // 4. Setup Form Submission
        document.getElementById("form-setup-interview").addEventListener("submit", (e) => {
            e.preventDefault();
            this.startInterviewSession();
        });

        // 5. Audio visualizer setup
        AudioEngineInstance.setupVisualizer("waveform-canvas");

        // Mic Button
        const micBtn = document.getElementById("btn-mic");
        micBtn.addEventListener("click", () => this.toggleMic());

        // Audio callbacks
        AudioEngineInstance.onTranscriptUpdate = (text) => {
            const box = document.getElementById("transcript-box");
            if (text.trim()) {
                box.innerHTML = `<span>${text}</span>`;
                document.getElementById("btn-next-question").disabled = false;
            } else {
                box.innerHTML = `<span class="placeholder-text">Your transcribed answer will appear here in real-time as you speak.</span>`;
                document.getElementById("btn-next-question").disabled = true;
            }
        };

        AudioEngineInstance.onStatusChange = (statusText, isRecording) => {
            document.getElementById("mic-status-label").textContent = statusText;
            document.getElementById("waveform-status-text").textContent = isRecording ? "" : "Click Mic to Speak";
            
            const micBtn = document.getElementById("btn-mic");
            if (isRecording) {
                micBtn.classList.add("recording");
            } else {
                micBtn.classList.remove("recording");
            }
        };

        AudioEngineInstance.onAiSpeakingChange = (isSpeaking) => {
            const avatarArea = document.querySelector(".avatar-animation-area");
            if (isSpeaking) {
                avatarArea.classList.add("speaking");
            } else {
                avatarArea.classList.remove("speaking");
            }
        };

        // Submit & Next question progression
        document.getElementById("btn-next-question").addEventListener("click", () => this.submitAnswerAndProgress());

        // End session early
        document.getElementById("btn-end-early").addEventListener("click", () => this.confirmEndSessionEarly());

        // 6. Tab bindings for Report page
        const reportTabBtns = document.querySelectorAll(".report-tab-btn");
        reportTabBtns.forEach(btn => {
            btn.addEventListener("click", (e) => {
                const targetTabId = e.currentTarget.getAttribute("data-tab");
                this.switchReportTab(targetTabId);
            });
        });

        // 7. Prep Assistant bindings
        document.getElementById("form-prep-study-plan").addEventListener("submit", (e) => {
            e.preventDefault();
            this.generateStudyPlanRoadmap();
        });
        document.getElementById("btn-run-skillgap").addEventListener("click", () => this.runSkillGapAnalysis());

        // Prep Tab switching
        const prepTabBtns = document.querySelectorAll(".prep-tab-btn");
        prepTabBtns.forEach(btn => {
            btn.addEventListener("click", (e) => {
                const targetTabId = e.currentTarget.getAttribute("data-tab");
                this.switchPrepTab(targetTabId);
            });
        });

        // 8. Run initial route
        this.route();
        this.fetchSessionsHistory();
    }

    navigateTo(hash) {
        window.location.hash = hash;
    }

    route() {
        const hash = window.location.hash || "#dashboard";
        
        // Hide all views
        for (const key in this.views) {
            this.views[key].classList.remove("active");
        }
        
        // Remove active class from menu
        for (const key in this.navLinks) {
            this.navLinks[key].classList.remove("active");
        }

        // Navigate views
        if (hash === "#dashboard") {
            this.views.dashboard.classList.add("active");
            this.navLinks.dashboard.classList.add("active");
            this.updateHeader("Candidate Dashboard", "Track your prep progress and start mock interviews.");
            this.fetchSessionsHistory();
            this.stopAllHardwareStreams();
        } else if (hash === "#setup") {
            this.views.setup.classList.add("active");
            this.navLinks.setup.classList.add("active");
            this.updateHeader("New Mock Interview", "Verify your camera setup and configure session parameters.");
            this.resetDiagnosticsChecklist();
            
            // Auto request permission prompt on page load
            this.requestPermissionsOnLoad().then(() => {
                this.initializeSetupCamera();
            });
        } else if (hash === "#prep") {
            this.views.prep.classList.add("active");
            this.navLinks.prep.classList.add("active");
            this.updateHeader("AI Preparation Assistant", "Get a customized study plan and run resume skill-gap audits.");
            this.stopAllHardwareStreams();
            this.fetchPrepPlansHistory();
        } else if (hash === "#settings") {
            this.views.settings.classList.add("active");
            this.navLinks.settings.classList.add("active");
            this.updateHeader("Configuration", "Manage your Gemini API key and offline switches.");
            this.stopAllHardwareStreams();
        } else if (hash.startsWith("#report/")) {
            const id = hash.split("/")[1];
            this.views.report.classList.add("active");
            this.updateHeader("Interview Report", "Examine detailed score reviews and behavioral visual timelines.");
            this.loadReportDetails(id);
            this.stopAllHardwareStreams();
        } else if (hash === "#interview") {
            if (!this.currentSessionId) {
                this.navigateTo("dashboard");
                return;
            }
            this.views.interview.classList.add("active");
            this.updateHeader("Mock Interview Room", "Answer the recruiter's questions clearly.");
            this.initializeInterviewCamera();
        }
    }

    updateHeader(title, subtitle) {
        document.getElementById("page-title").textContent = title;
        document.getElementById("page-subtitle").textContent = subtitle;
    }

    updateApiBadgeState() {
        const badge = document.getElementById("api-active-badge");
        const statusBox = document.getElementById("settings-status-box");
        const statusTitle = document.getElementById("settings-engine-status-title");
        const statusDesc = document.getElementById("settings-engine-status-desc");
        const connBadge = document.getElementById("connection-status");
        
        if (this.apiKey) {
            badge.classList.remove("hidden");
            if (statusBox) {
                statusBox.classList.add("active-state");
                statusTitle.innerHTML = `<i data-lucide="sparkles"></i> AI Engine Active (Gemini Multimodal)`;
                statusDesc.textContent = "Your Gemini API key is configured. The recruiter will analyze your facial expressions, speech speed, and resume details.";
            }
            connBadge.className = "status-badge online";
            connBadge.querySelector(".status-text").textContent = "AI Online Mode";
        } else {
            badge.classList.add("hidden");
            if (statusBox) {
                statusBox.classList.remove("active-state");
                statusTitle.innerHTML = `<i data-lucide="info"></i> Running in Offline Mode`;
                statusDesc.textContent = "Currently operating offline. Add your API key above to unlock realistic follow-up questions, resume parsing comparisons, and expression analyses.";
            }
            connBadge.className = "status-badge offline";
            connBadge.querySelector(".status-text").textContent = "Local Offline Mode";
        }
        lucide.createIcons();
    }

    async handleFileSelect(file) {
        const fileInfo = document.getElementById("resume-file-info");
        const dropText = document.querySelector(".drop-text");
        
        if (!file) {
            this.uploadedResumeFile = null;
            fileInfo.textContent = "";
            dropText.style.display = "block";
            this.resumeText = "";
            return;
        }

        const sizeMB = file.size / (1024 * 1024);
        if (sizeMB > 4) {
            alert("File exceeds 4MB size limit. Please upload a smaller file.");
            this.uploadedResumeFile = null;
            fileInfo.textContent = "";
            dropText.style.display = "block";
            this.resumeText = "";
            return;
        }

        this.uploadedResumeFile = file;
        fileInfo.textContent = `Attached: ${file.name} (${Math.round(sizeMB * 100) / 100} MB) - Parsing...`;
        dropText.style.display = "none";

        // Parse resume text instantly on upload
        const payload = new FormData();
        payload.append("resume", file);
        try {
            const response = await fetch(`${API_BASE_URL}/api/parse-resume`, {
                method: "POST",
                body: payload
            });
            if (!response.ok) throw new Error("Resume parse failed");
            const data = await response.json();
            this.resumeText = data.text;
            fileInfo.textContent = `Attached: ${file.name} (${Math.round(sizeMB * 100) / 100} MB) - Parsed!`;
        } catch (e) {
            console.error("Resume parsing error:", e);
            fileInfo.textContent = `Attached: ${file.name} (${Math.round(sizeMB * 100) / 100} MB) - Parse Failed (Text Mode Fallback)`;
            // Read as text as local fallback
            const reader = new FileReader();
            reader.onload = (e) => { this.resumeText = e.target.result; };
            reader.readAsText(file);
        }
    }

    stopAllHardwareStreams() {
        AudioEngineInstance.stopSpeaking();
        AudioEngineInstance.stopRecording();
        VideoEngineInstance.stopWebcam();
    }

    // --- Camera Setup Assistant (Feature 5) ---

    async requestPermissionsOnLoad() {
        console.log("[App] Automatically requesting media permissions on page load...");
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: true });
            stream.getTracks().forEach(track => track.stop());
            console.log("[App] Permissions check complete.");
        } catch (err) {
            console.warn("[App] Media permission request failed/denied:", err);
        }
    }

    resetDiagnosticsChecklist() {
        this.diagStatus = { camera: false, lighting: false, noise: false, face: false };
        document.getElementById("btn-begin-session").disabled = true;

        this.setDiagItemUI("diag-camera", "muted", "Not Checked");
        this.setDiagItemUI("diag-lighting", "muted", "Not Checked");
        this.setDiagItemUI("diag-noise", "muted", "Not Checked");
        this.setDiagItemUI("diag-face", "muted", "Not Checked");
        document.getElementById("noise-level-bar").style.width = "0%";

        document.getElementById("readiness-score-card").style.display = "none";
        document.getElementById("start-warning-box").style.display = "none";
    }

    setDiagItemUI(itemId, statusClass, valText) {
        const item = document.getElementById(itemId);
        if (!item) return;
        const icon = item.querySelector(".diag-icon");
        if (!icon) return;
        
        // Reset classes
        icon.setAttribute("class", `diag-icon ${statusClass}`);
        
        let lucideName = "help-circle";
        if (statusClass === "success") lucideName = "check-circle";
        else if (statusClass === "warning") lucideName = "alert-triangle";
        else if (statusClass === "danger") lucideName = "x-circle";
        
        icon.setAttribute("data-lucide", lucideName);
        item.querySelector("strong").textContent = valText;
        
        lucide.createIcons();
    }

    async initializeSetupCamera() {
        const started = await VideoEngineInstance.startWebcam("setup-video");
        if (started) {
            this.diagStatus.camera = true;
            this.setDiagItemUI("diag-camera", "success", "Connected");
            document.getElementById("webcam-status-label-setup").style.display = "none";
            console.log("[CameraEngine] Stream initialized successfully");
        } else {
            this.diagStatus.camera = false;
            this.setDiagItemUI("diag-camera", "danger", "No Webcam Allowed");
            document.getElementById("webcam-status-label-setup").textContent = "Allow camera access in settings";
            document.getElementById("webcam-status-label-setup").style.display = "block";
            console.warn("[CameraEngine] Webcam stream initialization failed");
        }
    }

    async runHardwareDiagnostics() {
        // Reset/Check webcam status first
        if (!this.diagStatus.camera) {
            await this.initializeSetupCamera();
        }

        let cameraScore = this.diagStatus.camera ? 20 : 0;
        let micScore = 0;
        let lightingScore = 0;
        let faceScore = 0;
        let noiseScore = 0;

        // 1. Lighting check
        let lightingValText = "Not Checked";
        let lightingClass = "muted";
        if (this.diagStatus.camera) {
            const lighting = VideoEngineInstance.getLightingStatus();
            console.log(`[VideoEngine] Lighting: ${lighting.status}, Value: ${lighting.value}`);
            if (lighting.status === "Excellent") {
                this.diagStatus.lighting = true;
                lightingScore = 20;
                lightingClass = "success";
                lightingValText = `Excellent (${lighting.value})`;
            } else if (lighting.status === "Good") {
                this.diagStatus.lighting = true;
                lightingScore = 20;
                lightingClass = "success";
                lightingValText = `Good (${lighting.value})`;
            } else if (lighting.status === "Fair") {
                this.diagStatus.lighting = true; // allow but lower score
                lightingScore = 10;
                lightingClass = "warning";
                lightingValText = `Fair (${lighting.value})`;
            } else {
                this.diagStatus.lighting = false;
                lightingScore = 0;
                lightingClass = "danger";
                lightingValText = `Poor (${lighting.value})`;
            }
        } else {
            lightingClass = "danger";
            lightingValText = "Camera Unavailable";
        }
        this.setDiagItemUI("diag-lighting", lightingClass, lightingValText);

        // 2. Face detection check
        let faceValText = "Not Checked";
        let faceClass = "muted";
        if (this.diagStatus.camera) {
            const faceResult = VideoEngineInstance.analyzeFacePresence();
            console.log(`[VideoEngine] Face Status: ${faceResult.status}, Ratio: ${faceResult.skinPercentage}%`);
            if (faceResult.detected) {
                if (faceResult.centered && faceResult.sizeOk) {
                    this.diagStatus.face = true;
                    faceScore = 20;
                    faceClass = "success";
                    faceValText = "Optimal";
                } else if (!faceResult.centered && faceResult.sizeOk) {
                    this.diagStatus.face = true; // allow but lower score
                    faceScore = 10;
                    faceClass = "warning";
                    faceValText = "Not Centered";
                } else {
                    this.diagStatus.face = true; // allow but warning
                    faceScore = 10;
                    faceClass = "warning";
                    faceValText = faceResult.status; // e.g. "Too Close" / "Too Far Away"
                }
            } else {
                this.diagStatus.face = false;
                faceScore = 0;
                faceClass = "danger";
                faceValText = "No Face Detected";
            }
        } else {
            faceClass = "danger";
            faceValText = "Camera Unavailable";
        }
        this.setDiagItemUI("diag-face", faceClass, faceValText);

        // 3. Audio noise check
        this.setDiagItemUI("diag-noise", "muted", "Listening...");
        const noiseResult = await AudioEngineInstance.measureAmbientNoise((noiseVal) => {
            // Live progress bar fluctuation
            document.getElementById("noise-level-bar").style.width = `${noiseVal}%`;
        });

        let noiseValText = "Not Checked";
        let noiseClass = "muted";

        if (noiseResult.value === -1) {
            this.diagStatus.noise = false;
            micScore = 0;
            noiseScore = 0;
            noiseClass = "danger";
            noiseValText = "Mic Blocked";
            console.warn("[AudioEngine] Microphone is blocked or error occurred");
        } else {
            this.diagStatus.noise = true;
            micScore = 20; // microphone is connected and working
            console.log(`[AudioEngine] Noise baseline: ${noiseResult.value}, Category: ${noiseResult.category}`);
            if (noiseResult.category === "Quiet") {
                noiseScore = 20;
                noiseClass = "success";
                noiseValText = `Quiet Room (${noiseResult.value})`;
            } else if (noiseResult.category === "Moderate") {
                noiseScore = 10;
                noiseClass = "warning";
                noiseValText = `Moderate Noise (${noiseResult.value})`;
            } else {
                noiseScore = 0;
                noiseClass = "danger";
                noiseValText = `Too Noisy (${noiseResult.value})`;
            }
        }
        this.setDiagItemUI("diag-noise", noiseClass, noiseValText);

        const totalReadinessScore = cameraScore + micScore + lightingScore + faceScore + noiseScore;
        this.readinessScore = totalReadinessScore;
        console.log(`[App] Readiness score calculated: ${totalReadinessScore}/100`);

        // Display readiness card
        const scoreCard = document.getElementById("readiness-score-card");
        scoreCard.style.display = "block";
        document.getElementById("readiness-score-val").textContent = `${totalReadinessScore}/100`;
        document.getElementById("readiness-progress-bar").style.width = `${totalReadinessScore}%`;

        // Generate status details
        let details = "";
        let criticalFailures = [];

        if (!this.diagStatus.camera) {
            criticalFailures.push("Webcam access");
        }
        if (noiseResult.value === -1) {
            criticalFailures.push("Microphone access");
        }
        if (faceScore === 0) {
            criticalFailures.push("Face presence");
        }

        if (criticalFailures.length > 0) {
            details = `Critical issues: Missing ${criticalFailures.join(", ")}.`;
        } else if (totalReadinessScore < 70) {
            details = "Setup is suboptimal. Please improve lighting, adjust face alignment, or find a quieter environment.";
        } else {
            details = "Perfect! Your environmental and hardware parameters meet all interview requirements.";
        }
        document.getElementById("readiness-status-details").textContent = details;

        // Button Locks and Warnings
        const beginBtn = document.getElementById("btn-begin-session");
        const warningBox = document.getElementById("start-warning-box");
        const warningText = document.getElementById("start-warning-text");

        const isFullyReady = (totalReadinessScore >= 70) && this.diagStatus.camera && (noiseResult.value !== -1) && (faceScore > 0);

        if (isFullyReady) {
            beginBtn.disabled = false;
            warningBox.style.display = "none";
        } else {
            beginBtn.disabled = true;
            warningBox.style.display = "flex";
            
            let warningMsg = "Cannot start session: ";
            let issues = [];
            if (!this.diagStatus.camera) issues.push("Grant camera access");
            if (noiseResult.value === -1) issues.push("Grant microphone access");
            if (faceScore === 0) issues.push("Ensure your face is visible");
            if (totalReadinessScore < 70) issues.push("Readiness score must be at least 70/100");
            
            warningText.textContent = warningMsg + issues.join(", ") + ".";
        }
    }

    // --- Interview Camera ---

    async initializeInterviewCamera() {
        const success = await VideoEngineInstance.startWebcam("interview-video");
        if (success) {
            this.startSecurityMonitoring();
        }
    }

    startSecurityMonitoring() {
        this.stopSecurityMonitoring();

        this.isSessionPaused = false;
        this.violationsLog = [];
        this.violationsDetailsLog = [];
        this.voiceViolationsCount = 0;
        this.deviceViolationsCount = 0;
        this.faceViolationsCount = 0;
        this.integrityScore = 100.0;

        // Reset pills
        this.resetSecurityPills();

        console.log("[App] Starting security monitoring loop...");
        this.securityCheckInterval = setInterval(() => {
            if (!this.currentSessionId) {
                this.stopSecurityMonitoring();
                return;
            }

            // 1. Check Face Metrics
            const faceMetrics = VideoEngineInstance.validateFaceMetrics();
            
            // 2. Check Prohibited Devices
            const prohibitedDevices = VideoEngineInstance.getProhibitedDevices();
            
            // 3. Check Multiple Speakers
            const speakerMetrics = AudioEngineInstance.detectMultipleSpeakers();
            
            // 4. Check Environment (Lighting / Noise)
            const lighting = VideoEngineInstance.getLightingStatus();
            let envText = "Good / Quiet";
            if (lighting && (lighting.status === "Poor" || lighting.status === "Fair")) {
                envText = `${lighting.status} Light / Quiet`;
            }
            const envBadge = document.getElementById("sec-env-status");
            if (envBadge) {
                envBadge.textContent = envText;
            }

            let violationDetected = false;
            let violationType = "";
            let violationTitle = "";
            let violationMessage = "";
            let violationDetails = "";
            let penalty = 0;

            // Priority 1: Prohibited Device Detected
            if (prohibitedDevices.length > 0) {
                violationDetected = true;
                violationType = "Device Detected";
                const dev = prohibitedDevices[0];
                violationTitle = "Security Alert: Electronic Device Detected";
                violationMessage = "Unauthorized electronic device detected in interview environment.";
                violationDetails = `${dev.type} (${Math.round(dev.confidence * 100)}% confidence)`;
                penalty = 15;
            }
            // Priority 2: Multiple Faces
            else if (faceMetrics.faceCount > 1) {
                violationDetected = true;
                violationType = "Multiple Faces";
                violationTitle = "Security Alert: Multiple Faces Detected";
                violationMessage = "Multiple individuals detected. Only one candidate is permitted.";
                violationDetails = `${faceMetrics.faceCount} faces visible`;
                penalty = 10;
            }
            // Priority 3: No Face
            else if (faceMetrics.faceCount === 0) {
                violationDetected = true;
                violationType = "No Face";
                violationTitle = "Security Alert: No Face Detected";
                violationMessage = "No candidate face detected. Please face the camera.";
                violationDetails = "Face missing from camera feed";
                penalty = 5;
            }
            // Priority 4: Multiple Speakers
            else if (speakerMetrics.multipleSpeakers) {
                violationDetected = true;
                violationType = "Multiple Voices";
                violationTitle = "Security Alert: Multiple Voices Detected";
                violationMessage = "Additional speaker detected. Only the candidate may participate in the interview.";
                violationDetails = `Speaker Count: ${speakerMetrics.count} (confidence ${Math.round(speakerMetrics.confidence * 100)}%)`;
                penalty = 10;
            }

            const overlay = document.getElementById("violation-overlay");
            const statusText = document.getElementById("violation-status-text");

            if (violationDetected) {
                // If not already in paused state, log violation and apply penalty once
                if (!this.isSessionPaused) {
                    this.isSessionPaused = true;
                    console.warn(`[App] Security violation: ${violationType} - ${violationDetails}`);
                    
                    const timestamp = new Date().toLocaleTimeString();
                    this.violationsLog.push(timestamp);
                    this.violationsDetailsLog.push({
                        type: violationType,
                        time: timestamp,
                        details: violationDetails
                    });

                    // Update counts & integrity score
                    if (violationType === "Device Detected") {
                        this.deviceViolationsCount++;
                    } else if (violationType === "Multiple Voices") {
                        this.voiceViolationsCount++;
                    } else {
                        this.faceViolationsCount++;
                    }
                    this.integrityScore = Math.max(0, this.integrityScore - penalty);

                    // Pause evaluation / recorder / speaker
                    AudioEngineInstance.pauseRecording();
                    AudioEngineInstance.pauseSpeaking();

                    // Show violation overlay
                    if (overlay) {
                        const titleEl = overlay.querySelector("h2");
                        if (titleEl) titleEl.textContent = violationTitle;
                        
                        const msgEl = document.getElementById("violation-message");
                        if (msgEl) msgEl.textContent = violationMessage;
                        
                        overlay.classList.remove("hidden");
                    }
                }
                
                if (statusText) {
                    statusText.textContent = `Status: Flagged (${violationType})`;
                }

                // Update UI pills to show error status
                this.updatePillsOnViolation(violationType, violationDetails);

            } else {
                // No violation detected
                if (this.isSessionPaused) {
                    this.isSessionPaused = false;
                    console.log("[App] Security violation resolved. Resuming.");

                    if (overlay) {
                        overlay.classList.add("hidden");
                    }

                    AudioEngineInstance.resumeRecording();
                    AudioEngineInstance.resumeSpeaking();
                }

                // Reset pills to OK/green states
                this.resetSecurityPills();
            }
        }, 500);
    }

    updatePillsOnViolation(violationType, details) {
        const faceBadge = document.getElementById("sec-face-status");
        const voiceBadge = document.getElementById("sec-voice-status");
        const deviceBadge = document.getElementById("sec-device-status");
        const integrityBadge = document.getElementById("sec-integrity-score");

        if (integrityBadge) {
            integrityBadge.textContent = `${Math.round(this.integrityScore)}/100`;
        }

        if (violationType === "Multiple Faces" && faceBadge) {
            faceBadge.textContent = "Multiple Faces";
            faceBadge.style.background = "rgba(239, 68, 68, 0.1)";
            faceBadge.style.color = "var(--danger-color)";
        } else if (violationType === "No Face" && faceBadge) {
            faceBadge.textContent = "No Face Detected";
            faceBadge.style.background = "rgba(245, 158, 11, 0.1)";
            faceBadge.style.color = "var(--accent-gold)";
        } else if (violationType === "Multiple Voices" && voiceBadge) {
            voiceBadge.textContent = "Multiple Speakers";
            voiceBadge.style.background = "rgba(239, 68, 68, 0.1)";
            voiceBadge.style.color = "var(--danger-color)";
        } else if (violationType === "Device Detected" && deviceBadge) {
            deviceBadge.textContent = details;
            deviceBadge.style.background = "rgba(239, 68, 68, 0.1)";
            deviceBadge.style.color = "var(--danger-color)";
        }
    }

    resetSecurityPills() {
        const faceBadge = document.getElementById("sec-face-status");
        const voiceBadge = document.getElementById("sec-voice-status");
        const deviceBadge = document.getElementById("sec-device-status");
        const integrityBadge = document.getElementById("sec-integrity-score");

        if (faceBadge) {
            faceBadge.textContent = "1 Face (OK)";
            faceBadge.style.background = "rgba(16, 185, 129, 0.1)";
            faceBadge.style.color = "var(--accent-green)";
        }

        if (voiceBadge) {
            voiceBadge.textContent = "Single Speaker";
            voiceBadge.style.background = "rgba(16, 185, 129, 0.1)";
            voiceBadge.style.color = "var(--accent-green)";
        }

        if (deviceBadge) {
            deviceBadge.textContent = "No Devices";
            deviceBadge.style.background = "rgba(16, 185, 129, 0.1)";
            deviceBadge.style.color = "var(--accent-green)";
        }

        if (integrityBadge) {
            integrityBadge.textContent = `${Math.round(this.integrityScore)}/100`;
        }
    }

    stopSecurityMonitoring() {
        if (this.securityCheckInterval) {
            clearInterval(this.securityCheckInterval);
            this.securityCheckInterval = null;
        }
        this.isSessionPaused = false;
        
        const overlay = document.getElementById("violation-overlay");
        if (overlay) {
            overlay.classList.add("hidden");
        }
    }

    // --- API Session Operations ---

    async fetchSessionsHistory() {
        try {
            const response = await fetch(`${API_BASE_URL}/api/sessions`);
            if (!response.ok) throw new Error("Failed to fetch sessions");
            
            this.sessionsHistory = await response.json();
            
            updateDashboardStats(this.sessionsHistory);
            renderHistoryTable(this.sessionsHistory, (id) => this.navigateTo(`report/${id}`));
            initDashboardChart(this.sessionsHistory);
        } catch (err) {
            console.error("FastAPI backend is offline. Run ./run.sh first.", err);
            updateDashboardStats([]);
            renderHistoryTable([], null);
            initDashboardChart([]);
        }
    }

    async startInterviewSession() {
        const roleSelect = document.getElementById("select-role").value;
        const jobRole = roleSelect === "Custom" ? document.getElementById("input-custom-role").value : roleSelect;
        const level = document.getElementById("select-level").value;
        const focus = document.getElementById("select-type").value;

        // Stop setup camera before room launch
        VideoEngineInstance.stopWebcam();

        const formData = new FormData();
        formData.append("job_role", jobRole);
        formData.append("experience_level", level);
        formData.append("session_type", focus);
        
        if (this.apiKey) {
            formData.append("api_key", this.apiKey);
        }
        if (this.uploadedResumeFile) {
            formData.append("resume", this.uploadedResumeFile);
        }

        try {
            const response = await fetch(`${API_BASE_URL}/api/start-session`, {
                method: "POST",
                body: formData
            });

            if (!response.ok) throw new Error("Start session failed");

            const data = await response.json();
            this.currentSessionId = data.session_id;
            this.currentQuestion = data.first_question;
            
            this.sessionSeconds = 0;
            this.startTimer();
            
            this.navigateTo("interview");
            this.loadQuestionInRoom();
        } catch (err) {
            console.error(err);
            alert("Error launching mock interview room. Check connection.");
        }
    }

    loadQuestionInRoom() {
        if (!this.currentQuestion) return;

        document.getElementById("interview-progress-text").textContent = `Question ${this.currentQuestion.question_index} of 5`;
        document.getElementById("question-category").textContent = this.currentQuestion.category;
        
        const progressFill = (this.currentQuestion.question_index / 5) * 100;
        document.getElementById("interview-progress-fill").style.width = `${progressFill}%`;

        document.getElementById("question-prompt").textContent = this.currentQuestion.question_text;
        document.getElementById("transcript-box").innerHTML = `
            <span class="placeholder-text">Your transcribed answer will appear here in real-time as you speak.</span>
        `;
        document.getElementById("btn-next-question").disabled = true;

        this.questionStartTime = Date.now();

        // Speech synthesis trigger
        const speakActive = document.getElementById("check-tts").checked;
        if (speakActive) {
            AudioEngineInstance.speakText(
                this.currentQuestion.question_text,
                () => {},
                () => { this.startMicRecording(); }
            );
        } else {
            this.startMicRecording();
        }
    }

    startMicRecording() {
        AudioEngineInstance.startRecording();
    }

    toggleMic() {
        if (AudioEngineInstance.isRecording) {
            AudioEngineInstance.stopRecording();
        } else {
            AudioEngineInstance.startRecording();
        }
    }

    async submitAnswerAndProgress() {
        const transcriptText = AudioEngineInstance.finalTranscript || document.getElementById("transcript-box").innerText;
        if (!transcriptText || transcriptText.includes("Your transcribed answer will appear")) {
            alert("Transcribed text is required to proceed.");
            return;
        }

        AudioEngineInstance.stopRecording();
        AudioEngineInstance.stopSpeaking();

        const durationSeconds = Math.round((Date.now() - this.questionStartTime) / 1000);

        // UI progress loading states
        document.getElementById("question-prompt").textContent = "Recruiter is grading your answer and analyzing visual cues...";
        document.getElementById("btn-next-question").disabled = true;
        
        const avatarArea = document.querySelector(".avatar-animation-area");
        avatarArea.classList.add("speaking");

        // Take webcam screenshot snapshot frame JPEG blob (Feature 2)
        const frameBlob = await VideoEngineInstance.captureFrameBlob();

        const payload = new FormData();
        payload.append("session_id", this.currentSessionId);
        payload.append("question_id", this.currentQuestion.id);
        payload.append("transcript", transcriptText);
        payload.append("duration_seconds", durationSeconds);
        
        if (this.apiKey) {
            payload.append("api_key", this.apiKey);
        }
        if (frameBlob) {
            payload.append("face_frame", frameBlob, "frame.jpg");
        }

        try {
            const response = await fetch(`${API_BASE_URL}/api/submit-answer`, {
                method: "POST",
                body: payload
            });

            if (!response.ok) throw new Error("Submitting answer failed");

            const data = await response.json();
            
            if (data.next_question) {
                this.currentQuestion = data.next_question;
                this.loadQuestionInRoom();
            } else {
                this.finalizeSession();
            }
        } catch (err) {
            console.error(err);
            alert("Error connecting to server. Retrying submission is recommended.");
            document.getElementById("btn-next-question").disabled = false;
        } finally {
            avatarArea.classList.remove("speaking");
        }
    }

    async finalizeSession() {
        this.stopTimer();
        this.stopSecurityMonitoring();
        VideoEngineInstance.stopWebcam(); // Close camera stream

        document.getElementById("question-prompt").textContent = "Interview complete! Compiling final scorecard reports...";
        
        const payload = new FormData();
        payload.append("session_id", this.currentSessionId);
        if (this.apiKey) {
            payload.append("api_key", this.apiKey);
        }
        payload.append("violations_log", JSON.stringify(this.violationsLog || []));
        payload.append("readiness_score", this.readinessScore || 100);
        payload.append("multiple_voice_violations", this.voiceViolationsCount || 0);
        payload.append("device_violations", this.deviceViolationsCount || 0);
        payload.append("integrity_score", this.integrityScore !== undefined ? this.integrityScore : 100.0);
        payload.append("violations_details_log", JSON.stringify(this.violationsDetailsLog || []));

        try {
            const response = await fetch(`${API_BASE_URL}/api/end-session`, {
                method: "POST",
                body: payload
            });

            if (!response.ok) throw new Error("End session failed");

            const data = await response.json();
            const sid = this.currentSessionId;
            
            this.currentSessionId = null;
            this.currentQuestion = null;

            this.navigateTo(`report/${sid}`);
        } catch (err) {
            console.error(err);
            alert("Error finalising interview. Returning to dashboard.");
            this.navigateTo("dashboard");
        }
    }

    confirmEndSessionEarly() {
        const confirm = window.confirm("Are you sure you want to end this interview session? Your completed answers will still be graded.");
        if (confirm) {
            this.finalizeSession();
        }
    }

    // --- Report Page Controls (Feature 3) ---

    switchReportTab(targetTabId) {
        // Toggle tab buttons
        const tabBtns = document.querySelectorAll(".report-tab-btn");
        tabBtns.forEach(btn => {
            if (btn.getAttribute("data-tab") === targetTabId) {
                btn.classList.add("active");
            } else {
                btn.classList.remove("active");
            }
        });

        // Toggle tab sections
        const tabContents = document.querySelectorAll(".report-tab-content");
        tabContents.forEach(content => {
            if (content.id === targetTabId) {
                content.classList.add("active");
            } else {
                content.classList.remove("active");
            }
        });
    }

    async loadReportDetails(sessionId) {
        const overlay = document.getElementById("report-loading-overlay");
        const reportContainer = document.querySelector(".report-container");
        
        if (overlay) overlay.classList.remove("hidden");
        if (reportContainer) reportContainer.style.opacity = "0.15";

        try {
            const response = await fetch(`${API_BASE_URL}/api/report/${sessionId}`);
            if (!response.ok) {
                const errData = await response.json().catch(() => ({}));
                throw new Error(errData.detail || "Failed to load report from server");
            }
            
            const data = await response.json();
            const s = data.session;
            const qaList = data.qa;
            const r = data.report || {};

            // Reset tab defaults
            this.switchReportTab("report-tab-summary");

            // 1. Summary Cards Population
            document.getElementById("report-overall-score").textContent = s.overall_score !== null ? `${Math.round(s.overall_score)}` : "--";
            
            const overallScore = Math.round(s.overall_score || 0);
            const gauge = document.querySelector(".report-score-gauge");
            if (gauge) {
                gauge.style.background = `conic-gradient(var(--accent-cyan) 0% ${overallScore}%, rgba(255,255,255,0.05) ${overallScore}% 100%)`;
            }

            document.getElementById("report-metadata").textContent = `Role: ${s.job_role} | Level: ${s.experience_level} | Focus: ${s.session_type}`;
            
            const cleanFeedback = s.general_feedback ? s.general_feedback.replace(/\n/g, '<br>') : "No summary feedback available.";
            document.getElementById("report-summary-feedback").innerHTML = cleanFeedback;

            // Compute statistics metrics
            const totalDuration = qaList.reduce((acc, q) => acc + q.duration_seconds, 0);
            const totalWords = qaList.reduce((acc, q) => acc + q.transcript.split(/\s+/).filter(Boolean).length, 0);
            const avgWpm = totalDuration > 0 ? Math.round((totalWords / totalDuration) * 60) : 0;
            const avgRespTime = qaList.length > 0 ? (totalDuration / qaList.length).toFixed(1) : 0;

            // Populate Statistics Grid Cards
            document.getElementById("stat-total-duration").textContent = r.total_duration_seconds !== undefined ? `${Math.round(r.total_duration_seconds)}s` : `${totalDuration}s`;
            document.getElementById("stat-q-asked").textContent = r.questions_asked !== undefined ? r.questions_asked : qaList.length;
            document.getElementById("stat-q-answered").textContent = r.questions_answered !== undefined ? r.questions_answered : qaList.length;
            document.getElementById("stat-avg-response-time").textContent = r.average_response_time !== undefined ? `${r.average_response_time}s` : `${avgRespTime}s`;

            // 2. QA Responses Tab Population
            const qaContainer = document.getElementById("report-qa-list");
            qaContainer.innerHTML = "";

            qaList.forEach(item => {
                const card = document.createElement("div");
                card.className = "qa-item-card";

                const fillers = analyzeFillerWords(item.transcript);
                const fillerCount = Object.values(fillers).reduce((a,b)=>a+b, 0);
                
                const speedAlertClass = (item.speaking_speed_wpm < 90 || item.speaking_speed_wpm > 160) ? "metric-pill alert" : "metric-pill";
                const fillerAlertClass = fillerCount > 3 ? "metric-pill alert" : "metric-pill";

                let metricsHTML = `
                    <div class="metric-pill">
                        <i data-lucide="clock"></i>
                        <span>Duration: ${item.duration_seconds}s</span>
                    </div>
                    <div class="${speedAlertClass}">
                        <i data-lucide="zap"></i>
                        <span>Speed: ${item.speaking_speed_wpm} WPM</span>
                    </div>
                `;

                if (fillerCount > 0) {
                    metricsHTML += `
                        <div class="${fillerAlertClass}">
                            <i data-lucide="alert-triangle"></i>
                            <span>Fillers: ${fillerCount} (${Object.entries(fillers).map(([k,v]) => `${k}:${v}`).join(", ")})</span>
                        </div>
                    `;
                }

                card.innerHTML = `
                    <div class="qa-item-header">
                        <span class="qa-item-title">Question ${item.question_index} - ${escapeHtml(item.category)}</span>
                        <span class="qa-item-score-badge">Score: ${item.score}%</span>
                    </div>
                    
                    <div class="qa-text-block">
                        <div class="qa-label-small">Question</div>
                        <div class="qa-question-text">${escapeHtml(item.question_text)}</div>
                    </div>
                    
                    <div class="qa-text-block">
                        <div class="qa-label-small">Response Transcript</div>
                        <div class="qa-answer-text">"${escapeHtml(item.transcript)}"</div>
                    </div>
                    
                    <div class="qa-label-small">Speech Performance Metrics</div>
                    <div class="qa-metrics-row">
                        ${metricsHTML}
                    </div>
                    
                    <div class="qa-text-block">
                        <div class="qa-label-small">Evaluation Assessment</div>
                        <div class="qa-feedback-text">${item.feedback.replace(/\n/g, '<br>')}</div>
                    </div>
                    
                    ${item.grammar_corrections ? `
                        <div class="qa-corrections-text">
                            <strong>Grammar & Fluency Suggestions:</strong><br>
                            ${escapeHtml(item.grammar_corrections)}
                        </div>
                    ` : ""}
                `;
                qaContainer.appendChild(card);
            });

            // 3. Behavioral and Expressions Timeline
            const timelineContainer = document.getElementById("report-behavioral-timeline");
            timelineContainer.innerHTML = "";

            qaList.forEach(item => {
                const node = document.createElement("div");
                node.className = "timeline-node";

                const label = item.expression_label || "Neutral";
                const detail = item.expression_detail || "Webcam frame analysis is deactivated in local offline mode.";
                const labelClass = label.toLowerCase();

                node.innerHTML = `
                    <div class="timeline-dot ${labelClass}"></div>
                    <div class="timeline-content-card">
                        <div class="timeline-header">
                            <span class="timeline-q-title">Question ${item.question_index} Responses</span>
                            <span class="expression-tag ${labelClass}">${escapeHtml(label)}</span>
                        </div>
                        <p class="timeline-text">${escapeHtml(detail)}</p>
                        <p class="timeline-text" style="color: var(--text-muted); font-size: 11px; margin-top: 6px;">
                            Speaking Speed: ${item.speaking_speed_wpm} WPM | Clarity: ${item.communication_score}/100
                        </p>
                    </div>
                `;
                timelineContainer.appendChild(node);
            });

            // 4. Populate Detailed Scores and Recommendations
            
            // Technical subscores
            this.setBreakdownVal("bar-tech-knowledge-score", "val-tech-knowledge-score", r.tech_knowledge_score !== undefined ? r.tech_knowledge_score : s.technical_score);
            this.setBreakdownVal("bar-problem-solving-score", "val-problem-solving-score", r.problem_solving_score !== undefined ? r.problem_solving_score : s.technical_score);
            this.setBreakdownVal("bar-domain-knowledge-score", "val-domain-knowledge-score", r.domain_knowledge_score !== undefined ? r.domain_knowledge_score : s.technical_score);

            // Communication subscores
            this.setBreakdownVal("bar-speaking-clarity-score", "val-speaking-clarity-score", r.speaking_clarity_score !== undefined ? r.speaking_clarity_score : s.communication_score);
            this.setBreakdownVal("bar-fluency-score", "val-fluency-score", r.fluency_score !== undefined ? r.fluency_score : s.communication_score);

            document.getElementById("report-pace-analysis").textContent = r.speaking_pace_analysis || "Optimal";
            document.getElementById("report-vocabulary-quality").textContent = r.vocabulary_quality || "Good";

            // Speech & Voice Analytics
            document.getElementById("stat-avg-wpm").textContent = `${r.average_speaking_speed !== undefined ? Math.round(r.average_speaking_speed) : (avgWpm || 130)} WPM`;
            document.getElementById("stat-filler-count").textContent = `${r.filler_word_count !== undefined ? r.filler_word_count : 0} count`;
            
            // Build a detail string of filler words
            let fillerString = "None detected.";
            const allFillers = {};
            qaList.forEach(q => {
                const fillers = analyzeFillerWords(q.transcript);
                for (const [k, v] of Object.entries(fillers)) {
                    allFillers[k] = (allFillers[k] || 0) + v;
                }
            });
            if (Object.keys(allFillers).length > 0) {
                fillerString = Object.entries(allFillers).map(([k, v]) => `"${k}": ${v}`).join(", ");
            }
            document.getElementById("report-filler-word-details").textContent = fillerString;

            // Behavioral & Body Language subscores
            this.setBreakdownVal("bar-confidence-score", "val-confidence-score", r.confidence_score !== undefined ? r.confidence_score : 80);
            this.setBreakdownVal("bar-eye-contact-score", "val-eye-contact-score", r.eye_contact_score !== undefined ? r.eye_contact_score : 85);
            this.setBreakdownVal("bar-attention-score", "val-attention-score", r.attention_score !== undefined ? r.attention_score : 90);
            this.setBreakdownVal("bar-engagement-score", "val-engagement-score", r.engagement_score !== undefined ? r.engagement_score : 85);
            this.setBreakdownVal("bar-professionalism-score", "val-professionalism-score", r.professionalism_score !== undefined ? r.professionalism_score : 90);

            // Visual Analytics Summary
            document.getElementById("stat-avg-eye-contact").textContent = `${Math.round(r.average_eye_contact !== undefined ? r.average_eye_contact : 85)}%`;
            document.getElementById("stat-avg-confidence").textContent = `${Math.round(r.average_confidence !== undefined ? r.average_confidence : 80)}%`;
            document.getElementById("stat-attention-consistency").textContent = `${Math.round(r.attention_consistency !== undefined ? r.attention_consistency : 90)}%`;

            // 5. Security Integrity Scorecard (Part 2)
            const integrityAssessment = r.integrity_assessment || "PASS";
            const integrityScore = r.integrity_score !== undefined ? r.integrity_score : 100;
            
            const iaBadge = document.getElementById("report-integrity-assessment");
            if (iaBadge) {
                iaBadge.textContent = integrityAssessment;
                if (integrityAssessment === "PASS") {
                    iaBadge.style.color = "var(--accent-green)";
                    iaBadge.style.background = "rgba(16, 185, 129, 0.1)";
                } else {
                    iaBadge.style.color = "var(--danger-color)";
                    iaBadge.style.background = "rgba(239, 68, 68, 0.1)";
                }
            }
            
            const isText = document.getElementById("report-integrity-score");
            if (isText) {
                isText.textContent = `${Math.round(integrityScore)}/100`;
            }
            
            const fViolations = r.multiple_face_violations !== undefined ? r.multiple_face_violations : 0;
            const vViolations = r.multiple_voice_violations !== undefined ? r.multiple_voice_violations : 0;
            const dViolations = r.device_violations !== undefined ? r.device_violations : 0;
            
            const fCompliance = Math.max(0, 100 - fViolations * 15);
            const vCompliance = Math.max(0, 100 - vViolations * 10);
            const dCompliance = Math.max(0, 100 - dViolations * 15);
            
            this.setBreakdownVal("bar-face-compliance", "val-face-compliance", fCompliance);
            this.setBreakdownVal("bar-voice-compliance", "val-voice-compliance", vCompliance);
            this.setBreakdownVal("bar-device-compliance", "val-device-compliance", dCompliance);
            
            const totalSecViolations = fViolations + vViolations + dViolations;
            const totalSecCount = document.getElementById("stat-violations-total-count");
            if (totalSecCount) {
                totalSecCount.textContent = totalSecViolations;
            }
            
            const secViolationsList = document.getElementById("report-security-violations-list");
            if (secViolationsList) {
                secViolationsList.innerHTML = "";
                let detailsLog = [];
                try {
                    if (r.violations_details_log) {
                        detailsLog = JSON.parse(r.violations_details_log);
                    }
                } catch (e) {
                    console.error("Error parsing security violations details log:", e);
                }
                
                if (detailsLog.length === 0) {
                    const li = document.createElement("li");
                    li.textContent = "No security violations logged during session.";
                    secViolationsList.appendChild(li);
                } else {
                    detailsLog.forEach(v => {
                        const li = document.createElement("li");
                        li.style.marginBottom = "6px";
                        li.innerHTML = `<strong style="color: var(--danger-color);">${escapeHtml(v.type)}</strong> at ${escapeHtml(v.time)} - <span style="color: var(--text-secondary);">${escapeHtml(v.details)}</span>`;
                        secViolationsList.appendChild(li);
                    });
                }
            }

            // Strengths and Improvements
            document.getElementById("insight-tech-strengths").textContent = r.technical_strengths || "Strong conceptual understanding displayed across responses.";
            document.getElementById("insight-comm-strengths").textContent = r.communication_strengths || "Structured presentation and articulate grammar structure.";
            document.getElementById("insight-behavioral-strengths").textContent = r.behavioral_strengths || "Highly professional, confident composure and eye contact.";

            document.getElementById("insight-weak-tech").textContent = r.weak_technical_areas || "Needs deeper elaboration on system scalability concepts.";
            document.getElementById("insight-comm-issues").textContent = r.communication_issues || "Slight speaking rate speed-up in challenging questions.";
            document.getElementById("insight-confidence-issues").textContent = r.confidence_issues || "Minor pauses indicating slight hesitation in specific parts.";
            document.getElementById("insight-behavioral-issues").textContent = r.behavioral_issues || "No significant visual alignment deviations observed.";

            // Personalized Recommendations
            document.getElementById("insight-roadmap").textContent = r.learning_roadmap || "1. Dive deeper into distributed system designs.\n2. Study caching strategies (Redis/Memcached).\n3. Re-evaluate time complexity tradeoffs.";
            document.getElementById("insight-practice").textContent = r.practice_suggestions || "1. Practice coding problems on binary search trees.\n2. Perform mock interviews under strict timed conditions.";
            document.getElementById("insight-tips").textContent = r.improvement_tips || "1. Maintain a steadier speaking pace.\n2. Structure coding solutions starting from naive to optimal.";
            document.getElementById("insight-resources").textContent = r.recommended_resources || "1. 'Designing Data-Intensive Applications' by Martin Kleppmann\n2. GeeksForGeeks System Design Track";
            
            // Overall summary/badge items
            document.getElementById("report-grade-val").textContent = r.grade || (s.overall_score >= 90 ? "A" : s.overall_score >= 80 ? "B" : s.overall_score >= 70 ? "C" : "D");
            document.getElementById("report-final-rec-val").textContent = r.final_recommendation || "Interview Ready";
            document.getElementById("report-readiness-val").textContent = `${Math.round(r.readiness_score || s.readiness_score || 100)}/100`;

            lucide.createIcons();
            if (reportContainer) reportContainer.style.opacity = "1";
        } catch (err) {
            console.error(err);
            alert("Error loading performance report: " + err.message);
            this.navigateTo("dashboard");
        } finally {
            if (overlay) overlay.classList.add("hidden");
        }
    }

    setBreakdownVal(barId, valId, val) {
        const score = val !== null ? Math.round(val) : 0;
        document.getElementById(barId).style.width = `${score}%`;
        document.getElementById(valId).textContent = `${score}/100`;
    }

    async exportReportPDF(sessionId) {
        const btn = document.getElementById("btn-export-pdf");
        const originalHtml = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = `<i data-lucide="loader" class="animate-spin"></i> <span>Exporting PDF...</span>`;
        lucide.createIcons();

        try {
            const url = `${API_BASE_URL}/api/report/${sessionId}/pdf`;
            const response = await fetch(url);
            if (!response.ok) {
                throw new Error("Failed to export PDF report from server.");
            }

            const blob = await response.blob();
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = downloadUrl;
            a.download = `Interview_Report_Session_${sessionId}.pdf`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(downloadUrl);
        } catch (err) {
            console.error(err);
            alert("Error exporting PDF: " + err.message);
        } finally {
            btn.disabled = false;
            btn.innerHTML = originalHtml;
            lucide.createIcons();
        }
    }

    // --- AI Prep Assistant Operations (Feature 4) ---

    switchPrepTab(targetTabId) {
        const tabBtns = document.querySelectorAll(".prep-tab-btn");
        tabBtns.forEach(btn => {
            if (btn.getAttribute("data-tab") === targetTabId) {
                btn.classList.add("active");
            } else {
                btn.classList.remove("active");
            }
        });

        const tabContents = document.querySelectorAll(".prep-tab-content");
        tabContents.forEach(content => {
            if (content.id === targetTabId) {
                content.classList.add("active");
            } else {
                content.classList.remove("active");
            }
        });
    }

    async generateStudyPlanRoadmap() {
        const role = document.getElementById("prep-role").value;
        const level = document.getElementById("prep-level").value;
        const timeline = document.getElementById("prep-timeline").value;

        document.getElementById("btn-generate-prep").disabled = true;
        document.getElementById("btn-generate-prep").innerHTML = `
            <i data-lucide="loader" class="animate-spin"></i><span>Generating Roadmap...</span>
        `;
        lucide.createIcons();

        const formData = new FormData();
        formData.append("job_role", role);
        formData.append("experience_level", level);
        formData.append("timeline", timeline);
        if (this.apiKey) {
            formData.append("api_key", this.apiKey);
        }
        if (this.resumeText) {
            formData.append("resume_text", this.resumeText);
        }

        try {
            const response = await fetch(`${API_BASE_URL}/api/generate-study-plan`, {
                method: "POST",
                body: formData
            });

            if (!response.ok) throw new Error("Plan generation failed");

            const data = await response.json();
            
            this.renderGeneratedPlan(data);
            this.fetchPrepPlansHistory(); // Refresh history
        } catch (e) {
            console.error("Study plan generation failed:", e);
            alert("Error generating plan. Verify uvicorn is running.");
        } finally {
            document.getElementById("btn-generate-prep").disabled = false;
            document.getElementById("btn-generate-prep").innerHTML = `
                <i data-lucide="sparkles"></i><span>Generate Study Plan</span>
            `;
            lucide.createIcons();
        }
    }

    renderGeneratedPlan(data) {
        document.getElementById("study-plan-title").textContent = `Tailored Study Plan: ${data.job_role} (${data.experience_level})`;
        document.getElementById("study-plan-desc").textContent = `A customized study plan optimized for a timeline of ${data.timeline}.`;

        const timelineContainer = document.getElementById("study-plan-timeline-container");
        timelineContainer.innerHTML = "";

        const schedule = data.study_schedule || [];
        if (schedule.length === 0) {
            timelineContainer.innerHTML = `<div class="table-empty">Could not load schedule roadmap.</div>`;
            return;
        }

        schedule.forEach(step => {
            const card = document.createElement("div");
            card.className = "study-step-card";

            let topicsHTML = "";
            step.topics.forEach(topic => {
                topicsHTML += `<li>${escapeHtml(topic)}</li>`;
            });

            let resourcesHTML = "";
            step.resources.forEach(res => {
                resourcesHTML += `<span class="study-resource-badge">${escapeHtml(res)}</span>`;
            });

            card.innerHTML = `
                <div class="study-step-header">
                    <span class="study-step-period">${escapeHtml(step.period)}</span>
                </div>
                <ul class="study-step-topics">
                    ${topicsHTML}
                </ul>
                <div class="study-step-resources-title">Suggested Study Resources</div>
                <div class="study-step-resources">
                    ${resourcesHTML}
                </div>
            `;
            timelineContainer.appendChild(card);
        });

        // Recommendations
        const recBlock = document.getElementById("study-plan-rec-container");
        const recList = document.getElementById("study-plan-recs-list");
        recList.innerHTML = "";

        const recs = data.recommendations || [];
        if (recs.length > 0) {
            recs.forEach(rec => {
                const li = document.createElement("li");
                li.textContent = rec;
                recList.appendChild(li);
            });
            recBlock.classList.remove("hidden");
        } else {
            recBlock.classList.add("hidden");
        }
    }

    async fetchPrepPlansHistory() {
        try {
            const response = await fetch(`${API_BASE_URL}/api/prep-plans`);
            if (!response.ok) throw new Error("Failed to load prep history");
            
            this.prepHistoryPlans = await response.json();
            
            const container = document.getElementById("historical-plans-list-container");
            container.innerHTML = "";

            if (this.prepHistoryPlans.length === 0) {
                container.innerHTML = `<span class="placeholder-text" style="font-size: 12px;">No plans generated yet.</span>`;
                return;
            }

            this.prepHistoryPlans.forEach(plan => {
                const item = document.createElement("div");
                item.className = "historical-plan-item";
                
                const date = new Date(plan.created_at).toLocaleDateString();

                item.innerHTML = `
                    <span class="historical-plan-role">${escapeHtml(plan.job_role)}</span>
                    <span class="historical-plan-meta">${plan.experience_level} Level | ${plan.timeline} (${date})</span>
                `;

                item.addEventListener("click", () => {
                    this.renderGeneratedPlan(plan);
                    this.switchPrepTab("prep-tab-schedule");
                });

                container.appendChild(item);
            });
        } catch (e) {
            console.error("Could not fetch prep history plans:", e);
        }
    }

    async runSkillGapAnalysis() {
        const jdText = document.getElementById("textarea-jd").value.trim();
        if (!jdText) {
            alert("Paste a Job Description description before starting.");
            return;
        }

        if (!this.resumeText) {
            alert("Please upload a PDF/TXT resume in the Configuration (Settings) or Setup tab first.");
            return;
        }

        const runBtn = document.getElementById("btn-run-skillgap");
        runBtn.disabled = true;
        runBtn.innerHTML = `<i data-lucide="loader" class="animate-spin"></i><span>Analyzing Gaps...</span>`;
        lucide.createIcons();

        const formData = new FormData();
        formData.append("resume_text", this.resumeText);
        formData.append("job_description", jdText);
        if (this.apiKey) {
            formData.append("api_key", this.apiKey);
        }

        try {
            const response = await fetch(`${API_BASE_URL}/api/analyze-skill-gap`, {
                method: "POST",
                body: formData
            });

            if (!response.ok) throw new Error("Audit failed");

            const data = await response.json();

            // Populate matched skills
            const matchedContainer = document.getElementById("skillgap-matched-list");
            matchedContainer.innerHTML = "";
            const matched = data.matched_skills || [];
            if (matched.length > 0) {
                matched.forEach(s => {
                    const li = document.createElement("li");
                    li.textContent = s;
                    matchedContainer.appendChild(li);
                });
            } else {
                matchedContainer.innerHTML = `<li style="border:none; background:transparent;">No matches detected.</li>`;
            }

            // Populate missing skills
            const missingContainer = document.getElementById("skillgap-missing-list");
            missingContainer.innerHTML = "";
            const missing = data.missing_skills || [];
            if (missing.length > 0) {
                missing.forEach(s => {
                    const li = document.createElement("li");
                    li.textContent = s;
                    missingContainer.appendChild(li);
                });
            } else {
                missingContainer.innerHTML = `<li style="border:none; background:transparent;">None! You meet all listed keyword thresholds.</li>`;
            }

            // Recommendations
            document.getElementById("skillgap-feedback-desc").innerHTML = data.recommendations ? data.recommendations.replace(/\n/g, '<br>') : "";

            // Show results container
            document.getElementById("skillgap-results-container").classList.remove("hidden");
        } catch (e) {
            console.error("Gap analyzer failed:", e);
            alert("Error matching skill gaps. Check connection.");
        } finally {
            runBtn.disabled = false;
            runBtn.innerHTML = `<i data-lucide="target"></i><span>Run Skill-Gap Analysis</span>`;
            lucide.createIcons();
        }
    }

    // --- Session Timers ---

    startTimer() {
        this.stopTimer();
        this.sessionSeconds = 0;
        document.getElementById("session-timer").textContent = "00:00";
        
        this.timerInterval = setInterval(() => {
            if (this.isSessionPaused) return;
            this.sessionSeconds++;
            const mins = Math.floor(this.sessionSeconds / 60);
            const secs = this.sessionSeconds % 60;
            
            const formatMins = String(mins).padStart(2, '0');
            const formatSecs = String(secs).padStart(2, '0');
            
            document.getElementById("session-timer").textContent = `${formatMins}:${formatSecs}`;
        }, 1000);
    }

    stopTimer() {
        if (this.timerInterval) {
            clearInterval(this.timerInterval);
            this.timerInterval = null;
        }
    }
}

// Instantiate
document.addEventListener("DOMContentLoaded", () => {
    window.AppControllerInstance = new AppController();
});
