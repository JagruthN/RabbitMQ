document.addEventListener('DOMContentLoaded', function() {
    // Redirect to login if not authenticated
    const token = localStorage.getItem('auth_token');
    if (!token) {
        window.location.href = 'login.html';
        return;
    }
    const vhostList = document.getElementById('vhost-list');
    const vhostForm = document.getElementById('vhost-form');
    const queuesSection = document.getElementById('queues-section');
    const queuesTableBody = document.querySelector('#queues-table tbody');
    const notification = document.getElementById('notification');
    let currentVhost = null;
    let updateTimer = null;
    const rowCache = new Map();

    // Helper for fetch with auth and 401 handling
    async function authFetch(url, options = {}) {
        options.headers = options.headers || {};
        options.headers['Authorization'] = 'Bearer ' + token;
        options.headers['Cache-Control'] = 'no-cache';
        options.headers['Pragma'] = 'no-cache';
        console.log("inside Auth fetch")
        let response = await fetch(url, options);
        if (response.status === 401) {
            localStorage.removeItem('auth_token');
            window.location.href = 'login.html';
            throw new Error('Unauthorized');
        }
        return response;
    }

    // Function to fetch and update queues with debouncing and DOM caching
    function updateQueues(vhost) {
        if (updateTimer) {
            clearTimeout(updateTimer);
        }
        updateTimer = setTimeout(() => {
            authFetch(`http://localhost:5000/queues?vhost=${encodeURIComponent(vhost)}`)
                .then(res => res.json())
                .then(data => {
                    if (data.queues) {
                        queuesSection.style.display = 'block';
                        const fragment = document.createDocumentFragment();
                        data.queues.forEach(q => {
                            const cacheKey = `${vhost}-${q.name}`;
                            let row = rowCache.get(cacheKey);
                            if (!row) {
                                row = document.createElement('tr');
                                row.innerHTML = `
                                    <td>${q.name}</td>
                                    <td class="message-count">${q.messages}</td>
                                    <td><button class="purge-btn" data-queue="${q.name}">Purge</button></td>
                                `;
                                rowCache.set(cacheKey, row);
                            } else {
                                row.querySelector('.message-count').textContent = q.messages;
                            }
                            fragment.appendChild(row.cloneNode(true));
                        });
                        queuesTableBody.innerHTML = '';
                        queuesTableBody.appendChild(fragment);
                    } else {
                        queuesSection.style.display = 'none';
                        notification.textContent = data.error || 'No queues found.';
                    }
                })
                .catch(() => {
                    queuesSection.style.display = 'none';
                    notification.textContent = 'Error fetching queues.';
                });
        }, 100); // Debounce time
    }

    // Fetch vhosts and populate radio buttons with optimized DOM manipulation
    authFetch('http://localhost:5000/vhosts')
        .then(res => res.json())
        .then(data => {
            if (data.vhosts && data.vhosts.length > 0) {
                const fragment = document.createDocumentFragment();
                data.vhosts.forEach((vhost, idx) => {
                    const label = document.createElement('label');
                    label.innerHTML = `
                        <input type="radio" name="vhost" value="${vhost}" ${idx === 0 ? 'checked' : ''}>
                        ${vhost}
                    `;
                    fragment.appendChild(label);
                });
                vhostList.innerHTML = '';
                vhostList.appendChild(fragment);
                // Set initial vhost and load its queues
                currentVhost = data.vhosts[0];
                updateQueues(currentVhost);
            } else {
                vhostList.textContent = 'No vhosts found.';
            }
        })
        .catch(() => {
            vhostList.textContent = 'Error fetching vhosts.';
        });

    // Handle radio button changes directly
    vhostList.addEventListener('change', function(e) {
        if (e.target.type === 'radio') {
            notification.textContent = '';
            currentVhost = e.target.value;
            updateQueues(currentVhost);
        }
    });

    // Remove form submit handler as we're handling radio changes directly
    vhostForm.addEventListener('submit', function(e) {
        e.preventDefault();
    });

    // Handle purge button click (event delegation)
    queuesTableBody.addEventListener('click', function(e) {
        if (e.target.classList.contains('purge-btn')) {
            const queue = e.target.getAttribute('data-queue');
            if (!currentVhost || !queue) return;
            if (!confirm(`Are you sure you want to purge queue "${queue}"?`)) return;
            authFetch('http://localhost:5000/queues/purge', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ vhost: currentVhost, queue })
            })
                .then(res => res.json())
                .then(data => {
                    if (data.message) {
                        notification.style.color = 'green';
                        notification.textContent = `Queue "${queue}" purged successfully.`;
                        // Update queues without form submission
                        updateQueues(currentVhost);
                    } else {
                        notification.style.color = '#d9534f';
                        notification.textContent = data.error || 'Failed to purge queue.';
                    }
                })
                .catch(() => {
                    notification.style.color = '#d9534f';
                    notification.textContent = 'Error purging queue.';
                });
        }
    });
});
