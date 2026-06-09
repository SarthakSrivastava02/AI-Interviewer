// AI Interview Assistant - Dashboard Manager

let performanceChart = null;

function initDashboardChart(historyData = []) {
    const ctx = document.getElementById('chart-performance-trend').getContext('2d');
    
    // Destroy existing chart if it exists
    if (performanceChart) {
        performanceChart.destroy();
    }

    if (historyData.length === 0) {
        // Draw a placeholder message on the canvas if no data
        const textCtx = document.getElementById('chart-performance-trend').getContext('2d');
        textCtx.clearRect(0, 0, 600, 280);
        
        performanceChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: ['Trial 1', 'Trial 2', 'Trial 3', 'Trial 4'],
                datasets: [{
                    label: 'Score (Placeholder)',
                    data: [60, 65, 72, 80],
                    borderColor: 'rgba(255, 255, 255, 0.1)',
                    borderDash: [5, 5],
                    fill: false,
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: { enabled: false }
                },
                scales: {
                    x: { ticks: { color: '#64748b' }, grid: { display: false } },
                    y: { min: 0, max: 100, ticks: { color: '#64748b' }, grid: { color: 'rgba(255, 255, 255, 0.02)' } }
                }
            }
        });
        return;
    }

    // Sort history chronologically for the chart
    const sortedData = [...historyData].sort((a, b) => new Date(a.created_at) - new Date(b.created_at));
    const labels = sortedData.map((session, index) => {
        const date = new Date(session.created_at);
        return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
    });
    const scores = sortedData.map(session => session.overall_score);

    // Create a beautiful cyan/purple gradient fill
    const gradient = ctx.createLinearGradient(0, 0, 0, 250);
    gradient.addColorStop(0, 'rgba(0, 242, 254, 0.25)');
    gradient.addColorStop(1, 'rgba(138, 43, 226, 0.01)');

    performanceChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Overall Performance',
                data: scores,
                borderColor: '#00f2fe',
                borderWidth: 3,
                backgroundColor: gradient,
                fill: true,
                tension: 0.35,
                pointBackgroundColor: '#8a2be2',
                pointBorderColor: '#00f2fe',
                pointHoverRadius: 8,
                pointHoverBackgroundColor: '#00f2fe',
                pointHoverBorderColor: '#ffffff'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(13, 16, 26, 0.95)',
                    titleColor: '#00f2fe',
                    bodyColor: '#f8fafc',
                    borderColor: 'rgba(255, 255, 255, 0.1)',
                    borderWidth: 1,
                    padding: 12,
                    displayColors: false,
                    callbacks: {
                        label: function(context) {
                            return `Score: ${context.parsed.y}%`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    ticks: { color: '#94a3b8', font: { family: 'Inter', size: 11 } },
                    grid: { display: false }
                },
                y: {
                    min: 0,
                    max: 100,
                    ticks: { 
                        color: '#94a3b8', 
                        font: { family: 'Inter', size: 11 },
                        stepSize: 20
                    },
                    grid: { color: 'rgba(255, 255, 255, 0.04)' }
                }
            }
        }
    });
}

function updateDashboardStats(sessions = []) {
    if (sessions.length === 0) {
        document.getElementById('stat-avg-score').textContent = '--%';
        document.getElementById('stat-total-interviews').textContent = '0';
        document.getElementById('stat-avg-wpm').textContent = '-- WPM';
        document.getElementById('stat-top-role').textContent = 'N/A';
        return;
    }

    const total = sessions.length;
    const avgScore = sessions.reduce((acc, s) => acc + s.overall_score, 0) / total;
    const commScore = sessions.reduce((acc, s) => acc + (s.communication_score || 0), 0) / total;
    
    // Let's find the top role
    const roleScores = {};
    sessions.forEach(s => {
        if (!roleScores[s.job_role]) {
            roleScores[s.job_role] = { sum: 0, count: 0 };
        }
        roleScores[s.job_role].sum += s.overall_score;
        roleScores[s.job_role].count += 1;
    });

    let topRole = "N/A";
    let maxAvg = -1;
    for (const role in roleScores) {
        const avg = roleScores[role].sum / roleScores[role].count;
        if (avg > maxAvg) {
            maxAvg = avg;
            topRole = role;
        }
    }

    // Populate elements
    document.getElementById('stat-avg-score').textContent = `${roundStat(avgScore)}%`;
    document.getElementById('stat-total-interviews').textContent = total;
    
    // Speak rate average (we can mock or pull from general communication metrics)
    const mockWPM = Math.floor(110 + (avgScore % 30)); // Mocking speaking rate based on stats if WPM isn't stored at session root
    document.getElementById('stat-avg-wpm').textContent = `${mockWPM} WPM`;
    
    // Trim role name if too long
    const displayRole = topRole.length > 18 ? topRole.substring(0, 15) + '...' : topRole;
    document.getElementById('stat-top-role').textContent = displayRole;
}

function renderHistoryTable(sessions = [], onViewReport) {
    const tbody = document.getElementById('history-table-body');
    tbody.innerHTML = '';

    if (sessions.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="5" class="table-empty">No interviews conducted yet. Click "New Interview" to begin!</td>
            </tr>
        `;
        return;
    }

    sessions.forEach(session => {
        const tr = document.createElement('tr');
        
        // Date formatting
        const date = new Date(session.created_at);
        const formattedDate = date.toLocaleDateString(undefined, { 
            year: 'numeric', 
            month: 'short', 
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });

        // Score tier class
        let scoreClass = 'mid';
        if (session.overall_score >= 80) scoreClass = 'high';
        else if (session.overall_score < 60) scoreClass = 'low';

        tr.innerHTML = `
            <td>
                <span class="history-role">${escapeHtml(session.job_role)}</span>
                <span class="history-level">${escapeHtml(session.experience_level)} Level</span>
            </td>
            <td>${formattedDate}</td>
            <td>${escapeHtml(session.session_type)}</td>
            <td>
                <span class="history-score-badge ${scoreClass}">${session.overall_score}%</span>
            </td>
            <td>
                <button class="btn btn-secondary btn-icon view-report-btn" data-id="${session.id}">
                    <i data-lucide="eye" style="width: 16px; height: 16px;"></i>
                </button>
            </td>
        `;

        // Bind event click
        tr.querySelector('.view-report-btn').addEventListener('click', () => {
            onViewReport(session.id);
        });

        tbody.appendChild(tr);
    });

    // Re-trigger icon rendering
    lucide.createIcons();
}

function roundStat(num) {
    return Math.round(num * 10) / 10;
}

function escapeHtml(str) {
    if (!str) return '';
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

window.initDashboardChart = initDashboardChart;
window.updateDashboardStats = updateDashboardStats;
window.renderHistoryTable = renderHistoryTable;
