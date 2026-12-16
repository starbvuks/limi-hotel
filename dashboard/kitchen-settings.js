const base = require("/opt/hotel-dashboard/settings.js");

module.exports = {
    ...base,
    functionGlobalContext: {
        fs: require("node:fs/promises"),
        https: require("node:https")
    }
};
