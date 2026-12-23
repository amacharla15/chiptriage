# the full image comes with git, which the api uses to read the history
FROM node:22
WORKDIR /app/api
COPY api/package.json api/package-lock.json ./
RUN npm ci
COPY api/tsconfig.json ./
COPY api/src src
RUN npm run build && npm prune --omit=dev
CMD ["node", "dist/server.js"]
