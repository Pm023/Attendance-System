const video = document.getElementById('webcam');
const canvas = document.getElementById('overlay');
const ctx = canvas.getContext('2d');
const terminalStatus = document.getElementById('terminal-status');
const liveClock = document.getElementById('live-clock');
const successOverlay = document.getElementById('success-overlay');

let socket;
let isSocketOpen = false;
let lastDetectionTime = 0;

// Initialize Webcam
async function setupWebcam() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ 
            video: true 
        });
        video.srcObject = stream;
        
        // Ensure the video plays and metadata is loaded
        video.onloadeddata = () => {
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            terminalStatus.innerHTML = '<i class="fas fa-satellite-dish"></i> System Ready';
            connectWebSocket();
        };
    } catch (err) {
        console.error("Webcam Error:", err);
        terminalStatus.innerHTML = '<i class="fas fa-times-circle"></i> Camera Error';
    }
}

// Connect to WebSocket
function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/attendance`;
    
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
        isSocketOpen = true;
        terminalStatus.innerHTML = '<i class="fas fa-circle-check" style="color:#10b981"></i> Scan Active';
        sendFrames();
    };

    socket.onclose = () => {
        isSocketOpen = false;
        terminalStatus.innerHTML = '<i class="fas fa-sync fa-spin"></i> Reconnecting...';
        setTimeout(connectWebSocket, 3000);
    };

    socket.onmessage = (event) => {
        const results = JSON.parse(event.data);
        handleResults(results);
    };
}

// Send frames to server
function sendFrames() {
    if (!isSocketOpen) return;

    const dummyCanvas = document.createElement('canvas');
    dummyCanvas.width = video.videoWidth;
    dummyCanvas.height = video.videoHeight;
    const dummyCtx = dummyCanvas.getContext('2d');
    
    dummyCtx.translate(dummyCanvas.width, 0);
    dummyCtx.scale(-1, 1);
    dummyCtx.drawImage(video, 0, 0);
    
    const base64Image = dummyCanvas.toDataURL('image/jpeg', 0.5);
    socket.send(JSON.stringify({ image: base64Image }));

    setTimeout(sendFrames, 250); 
}

function handleResults(results) {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    
    if (results.length === 0) return;

    results.forEach(res => {
        const [x1, y1, x2, y2] = res.box;
        const width = x2 - x1;
        const height = y2 - y1;
        const mirroredX1 = canvas.width - x2;

        // Draw HUD-style box
        ctx.strokeStyle = res.identity === "Unknown" ? "rgba(239, 68, 68, 0.5)" : "rgba(99, 102, 241, 0.5)";
        ctx.lineWidth = 2;
        ctx.setLineDash([5, 5]);
        ctx.strokeRect(mirroredX1, y1, width, height);

        if (res.status) {
            terminalStatus.innerHTML = `<i class="fas fa-fingerprint"></i> ${res.status}`;
        }

        if (res.status.includes("Successful")) {
            triggerSuccess(res);
        }
    });
}

function triggerSuccess(res) {
    // Cooldown to prevent multiple alerts
    const now = Date.now();
    if (now - lastDetectionTime < 5000) return;
    lastDetectionTime = now;

    const nameEl = document.getElementById('res-name');
    const idEl = document.getElementById('res-id');
    const timeEl = document.getElementById('res-time');
    const avatarEl = document.getElementById('res-avatar');
    const statusTitleEl = document.getElementById('res-status-title');
    const statusSubtitleEl = document.getElementById('res-status-subtitle');

    nameEl.innerText = res.identity;
    idEl.innerText = `ROLL: ${res.identity}`;
    timeEl.innerText = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    avatarEl.innerText = res.identity.charAt(0).toUpperCase();
    
    statusTitleEl.innerText = res.status;
    statusSubtitleEl.innerText = `Identification Verified for ${res.identity}`;

    successOverlay.classList.add('active');
}

function closeSuccess() {
    successOverlay.classList.remove('active');
    // Clear status text on terminal
    terminalStatus.innerHTML = '<i class="fas fa-circle-check" style="color:#10b981"></i> Scan Active';
}

// Update clock
setInterval(() => {
    liveClock.innerText = new Date().toLocaleTimeString();
}, 1000);

setupWebcam();
