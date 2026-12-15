FROM nodered/node-red:5.0.10@sha256:3622786c15b6f57f61bf1d0ece59d06a18b742c5c8955f588d189b6bee8dc97d
WORKDIR /usr/src/node-red
RUN npm install --no-audit --no-fund --omit=dev --save-exact @flowfuse/node-red-dashboard@1.40.1
COPY --chown=node-red:node-red settings.js flows.json /opt/hotel-dashboard/
ENV FLOWS=""

HEALTHCHECK --interval=5s --timeout=3s --start-period=10s CMD ["node", "-e", "fetch('http://127.0.0.1:1880/hotel/guest').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"]
CMD ["--settings", "/opt/hotel-dashboard/settings.js", "/opt/hotel-dashboard/flows.json"]
