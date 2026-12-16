const base = require("/opt/hotel-dashboard/settings.js");

module.exports = {
    ...base,
    httpStatic: [{ root: "/desk-assets", path: "/opt/hotel-dashboard/web" }],
    functionGlobalContext: {
        fs: require("node:fs/promises"),
        https: require("node:https")
    }
};
