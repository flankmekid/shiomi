document.addEventListener('alpine:init', () => {
    Alpine.store('scan', {
        modules: {
            whatsmyname:  { status: 'pending', findings: 0, topFindings: [] },
            sherlock:     { status: 'pending', findings: 0, topFindings: [] },
            maigret:      { status: 'pending', findings: 0, topFindings: [] },
            ghunt:        { status: 'pending', findings: 0, topFindings: [] },
            theharvester: { status: 'pending', findings: 0, topFindings: [] },
            pastebin:     { status: 'pending', findings: 0, topFindings: [] },
            ahmia:        { status: 'pending', findings: 0, topFindings: [] },
        },
        stats: { high: 0, medium: 0, low: 0, info: 0 },
        allFindings: [],
        graphNodes: [],
        graphEdges: [],
        scanComplete: false,
        activeTab: 'results',
        network: null,

        getIcon(status) {
            const icons = {
                pending:  '◌',
                running:  '⟳',
                waiting:  '●',
                done:     '✓',
                failed:   '✗',
                skipped:  '⊘',
            };
            return icons[status] || '◌';
        },

        initGraph() {
            if (this.network) return;
            // Defer until after Alpine processes x-show (container must be visible
            // before vis-network measures its dimensions, otherwise it gets 0x0)
            requestAnimationFrame(() => {
                if (typeof vis === 'undefined') {
                    const script = document.createElement('script');
                    script.src = 'https://cdnjs.cloudflare.com/ajax/libs/vis-network/9.1.2/standalone/umd/vis-network.min.js';
                    script.onload = () => this._createNetwork();
                    document.head.appendChild(script);
                } else {
                    this._createNetwork();
                }
            });
        },

        _createNetwork() {
            const container = document.getElementById('graph-container');
            if (!container) return;
            const data = {
                nodes: new vis.DataSet(this.graphNodes),
                edges: new vis.DataSet(this.graphEdges),
            };
            const options = {
                nodes: {
                    shape: 'dot', size: 10,
                    font: { color: '#e0e0e0' },
                    borderWidth: 2,
                },
                edges: {
                    width: 1,
                    color: { inherit: 'from' },
                    smooth: { type: 'continuous' },
                },
                physics: {
                    stabilization: false,
                    barnesHut: { gravitationalConstant: -2000, springConstant: 0.04, springLength: 95 },
                },
                interaction: { hover: true, tooltipDelay: 200 },
            };
            this.network = new vis.Network(container, data, options);
        },

        addGraphNode(id, label, group) {
            if (this.graphNodes.find(n => n.id === id)) return;
            const colorMap = {
                high:   '#ff4444',
                medium: '#ffaa00',
                low:    '#ffdd00',
                info:   '#4488ff',
                input:  '#00ff88',
            };
            const color = colorMap[group] || '#888';
            const node = { id, label, group, color: { background: color, border: color } };
            this.graphNodes.push(node);
            if (this.network) this.network.body.data.nodes.add(node);
        },

        addGraphEdge(from, to, label) {
            const id = `${from}-${to}`;
            if (this.graphEdges.find(e => e.id === id)) return;
            const edge = { id, from, to, label };
            this.graphEdges.push(edge);
            if (this.network) this.network.body.data.edges.add(edge);
        },
    });
});

document.addEventListener('DOMContentLoaded', () => {
    // Wait for Alpine to initialize the store before using it
    document.addEventListener('alpine:init', () => {}, { once: true });

    // Small delay to ensure Alpine store is ready
    setTimeout(() => {
        const store = Alpine.store('scan');

        // Seed input identifier nodes for the graph
        if (window.profileData) {
            (window.profileData.emails || []).forEach(email => {
                store.addGraphNode(`email:${email}`, email, 'input');
            });
            (window.profileData.usernames || []).forEach(username => {
                store.addGraphNode(`username:${username}`, username, 'input');
            });
        }

        const es = new EventSource('/sse');

        es.addEventListener('module_update', (e) => {
            const data = JSON.parse(e.data);
            const mod = store.modules[data.module.toLowerCase()];
            if (mod) {
                mod.status = data.status;
                if (data.findings_count !== undefined) {
                    mod.findings = data.findings_count;
                }
            }
        });

        es.addEventListener('finding', (e) => {
            const finding = JSON.parse(e.data);
            store.allFindings.push(finding);

            // Update module card stats
            const mod = store.modules[finding.module.toLowerCase()];
            if (mod) {
                mod.findings++;
                if (mod.topFindings.length < 3) {
                    mod.topFindings.push(finding);
                }
            }

            // Build graph nodes and edges
            if (finding.entity_type && finding.entity_value) {
                const nodeId = `${finding.entity_type}:${finding.entity_value}`;
                const nodeLabel = finding.entity_type === 'platform' ? finding.title : finding.entity_value;
                store.addGraphNode(nodeId, nodeLabel, finding.severity);

                // Find the source input identifier for the edge
                let sourceNodeId = null;
                if (finding.entity_type === 'platform' && finding.detail) {
                    try {
                        const match = finding.detail.match(/https?:\/\/[^ ]+/);
                        if (match) {
                            const url = new URL(match[0]);
                            const handle = url.pathname.split('/').filter(Boolean).pop();
                            if (handle && window.profileData && (window.profileData.usernames || []).includes(handle)) {
                                sourceNodeId = `username:${handle}`;
                            }
                        }
                    } catch (_) {}
                }
                if (!sourceNodeId && window.profileData) {
                    const usernames = window.profileData.usernames || [];
                    const emails = window.profileData.emails || [];
                    if (usernames.length > 0) sourceNodeId = `username:${usernames[0]}`;
                    else if (emails.length > 0) sourceNodeId = `email:${emails[0]}`;
                }
                if (sourceNodeId) {
                    store.addGraphEdge(sourceNodeId, nodeId, finding.module);
                }
            }
        });

        es.addEventListener('scan_stats', (e) => {
            const data = JSON.parse(e.data);
            store.stats = data.data || data;
        });

        es.addEventListener('scan_complete', (e) => {
            store.scanComplete = true;
            if (store.activeTab === 'graph' && store.network) {
                store.network.fit();
            }
        });
    }, 50);
});

function exportData() {
    fetch('/api/export-data')
        .then(r => r.json())
        .then(data => {
            const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'scan_results.json';
            a.click();
            URL.revokeObjectURL(url);
        });
}
