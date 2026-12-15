// Node-RED configuration for the loopback-only, single-tester dashboard.
module.exports = {
    httpAdminRoot: false,
    runtimeState: { enabled: false },
    exportGlobalContextKeys: false,
    httpRequestTimeout: 5000,
    contextStorage: {
        default: { module: "memory" },
        stay: { module: "localfilesystem", config: { flushInterval: 1 } }
    }
};
