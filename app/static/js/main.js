const video = document.getElementById('webcam');
const canvas = document.getElementById('overlay');
const ctx = canvas ? canvas.getContext('2d') : null;
const connectionStatus = document.getElementById('connection-status');
const liveResults = document.getElementById('live-results');
const sessionHitsElement = document.getElementById('session-hits');
const serverTime = document.getElementById('server-time');
const activityLog = document.getElementById('activity-log');
const attendeeModal = document.getElementById('attendee-modal');
const modalList = document.getElementById('modal-list');
const modalEmpty = document.getElementById('modal-empty');

let socket;
let isSocketOpen = false;
let sessionHits = 0;

async function initializeDashboard() {
    updateCount();
    syncActivityLog();
    connectWebSocket();
}

// Connect to WebSocket (Broadcast Network)
function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/attendance`;
    
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
        isSocketOpen = true;
        console.log("WebSocket connected successfully.");
        if (connectionStatus) {
            connectionStatus.innerHTML = '<i class="fas fa-check-circle"></i> Sync Active';
            connectionStatus.style.background = 'rgba(34, 197, 94, 0.2)';
            connectionStatus.style.color = '#4ade80';
        }
        
        // Immediate sync on connect
        updateCount();
        syncActivityLog();
        
        // HEARTBEAT: Keep socket alive indefinitely
        setInterval(() => {
            if (isSocketOpen) socket.send(JSON.stringify({ type: "ping" }));
        }, 25000); // 25s ping
    };

    socket.onclose = () => {
        isSocketOpen = false;
        if (connectionStatus) {
            connectionStatus.innerHTML = '<i class="fas fa-sync fa-spin"></i> Reconnecting...';
        }
        setTimeout(connectWebSocket, 3000);
    };

    socket.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            
            // 1. Handle explicit attendance update events
            if (data.type === "attendance_update") {
                updateCount();
                // Optionally refresh activity log if it's a global sync
                return;
            }

            // 2. Handle raw results (Broadcasting from Terminal)
            if (Array.isArray(data)) {
                data.forEach(res => {
                    // Only update UI if it's a successful punch
                    if (res.identity !== "Unknown" && res.status && res.status.includes("Successful")) {
                        updateCount();
                        updateActivity(res);
                        sessionHits++;
                        if (sessionHitsElement) {
                            sessionHitsElement.innerText = sessionHits;
                            // Visual trigger
                            sessionHitsElement.classList.add('glow');
                            setTimeout(() => sessionHitsElement.classList.remove('glow'), 1000);
                        }
                    }
                });
            }
        } catch (err) {
            console.error("WS Parse Error:", err);
        }
    };
}

// Initial Sync for Activity Log (Today's History)
async function syncActivityLog(dateStr = null) {
    const tableBody = document.getElementById('activity-table-body');
    if (!tableBody) return;
    try {
        // Use provided dateStr or default to Today's API
        const endpoint = dateStr ? `/logs` : '/today_attendees';
        const res = await fetch(endpoint);
        let attendees = await res.json();
        
        // If it's the full logs endpoint but we have a date filter, filter manually
        if (dateStr) {
            attendees = attendees.filter(a => a.date === dateStr);
        }

        tableBody.innerHTML = "";
        if (attendees.length > 0) {
            // Take last 15 entries (more for historical view)
            const limit = 15;
            attendees.slice(0, limit).reverse().forEach(person => {
                updateActivity({
                    identity: person.name,
                    status: person.status,
                    _historical_time: person.time
                });
            });
        } else {
            tableBody.innerHTML = `<tr><td colspan="3" style="text-align:center; padding: 3rem; opacity: 0.4;">
                <i class="fas fa-folder-open fa-2x"></i>
                <p>No records for this date</p>
            </td></tr>`;
        }
    } catch (e) {
        console.error("Sync Error:", e);
    }
}

// Refresh attendance count
async function updateCount() {
    try {
        const res = await fetch('/attendance_count');
        const data = await res.json();
        const element = document.getElementById('attendance-count');
        if (element) {
            element.innerText = data.count;
            // Add a subtle "pulse" animation when count changes
            element.classList.add('glow');
            setTimeout(() => element.classList.remove('glow'), 1000);
        }
    } catch (e) {}
}

// Show real-time check-in log on dashboard
function updateActivity(res) {
    const tableBody = document.getElementById('activity-table-body');
    if (!tableBody) return;
    
    // Use historical time if synced, otherwise local current time
    const time = res._historical_time || new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    
    const tr = document.createElement('tr');
    tr.style.borderBottom = '1px solid rgba(255,255,255,0.03)';
    tr.innerHTML = `
        <td style="padding: 0.75rem 0.5rem;">
            <div style="font-weight: 600;">${res.identity}</div>
        </td>
        <td style="padding: 0.75rem 0.5rem; color: var(--text-muted);">${time}</td>
        <td style="padding: 0.75rem 0.5rem;">
            <span class="badge badge-present" style="font-size: 0.65rem;">${res.status || 'Verified'}</span>
        </td>
    `;
    
    // Remove empty state
    if (tableBody.querySelector('i.fa-ghost') || tableBody.innerText.includes("Waiting")) {
        tableBody.innerHTML = "";
    }
    
    tableBody.prepend(tr);
    if (tableBody.children.length > 15) tableBody.lastChild.remove();
}

// Modal Logic
// Modal Logic: Enhanced for Today + History
async function openAttendeeModal() {
    attendeeModal.classList.add('active');
    loadModalData('today'); // Default view
}

async function loadModalData(type) {
    const title = document.getElementById('modal-title');
    if (title) title.innerText = type === 'today' ? "Today's Presentees" : "Historical Records";
    
    modalList.innerHTML = '<tr><td colspan="5" style="text-align:center; padding: 2rem;">Loading data...</td></tr>';
    
    try {
        const endpoint = type === 'today' ? '/today_attendees' : '/logs';
        const res = await fetch(endpoint);
        const attendees = await res.json();
        
        modalList.innerHTML = "";
        if (attendees.length === 0) {
            modalEmpty.style.display = "block";
        } else {
            modalEmpty.style.display = "none";
            attendees.forEach(person => {
                const tr = document.createElement('tr');
                // Backend fields vary slightly between /today_attendees and /logs
                const name = person.name;
                const id = person.student_id || person.id;
                const time = person.time;
                const date = person.date || new Date().toLocaleDateString('en-CA'); // Fallback to current date for today entries if field missing
                const status = person.status || 'Present';

                tr.innerHTML = `
                    <td style="font-weight:600">${name}</td>
                    <td><code>${id}</code></td>
                    <td style="color:var(--text-muted)">${date}</td>
                    <td>${time}</td>
                    <td><span class="badge badge-present">${status}</span></td>
                `;
                modalList.appendChild(tr);
            });
        }
    } catch (err) {
        modalList.innerHTML = '<tr><td colspan="5" style="color:var(--danger); text-align:center; padding: 2rem;">Failed to load data</td></tr>';
    }
}

function closeAttendeeModal(event) {
    if (event.target === attendeeModal) {
        attendeeModal.classList.remove('active');
    }
}

// Update clock and date
const dateElement = document.getElementById('today-date');
if (dateElement) {
    dateElement.innerText = new Date().toLocaleDateString('en-US', { weekday: 'long', month: 'short', day: 'numeric' });
}

if (serverTime) {
    setInterval(() => {
        serverTime.innerText = new Date().toLocaleTimeString();
    }, 1000);
}

// Initial init
if (document.getElementById('attendance-count')) {
    const dashFilter = document.getElementById('dashboard-date-filter');
    if (dashFilter) {
        dashFilter.value = new Date().toISOString().split('T')[0];
        dashFilter.addEventListener('change', (e) => syncActivityLog(e.target.value));
    }
    initializeDashboard();
}
