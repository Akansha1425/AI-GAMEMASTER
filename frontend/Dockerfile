# Development/standalone UI container. Production UI is served by the backend
# image in backend/Dockerfile so http://localhost:8000/ works with one process.
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
