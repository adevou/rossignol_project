FROM node:20-alpine

RUN apk add --no-cache git python3 make g++

WORKDIR /app

COPY package.json ./
RUN npm install --omit=dev

COPY server.js ./

RUN mkdir -p /data/auth

ENV BAILEYS_PORT=3002
ENV BAILEYS_AUTH_DIR=/data/auth

EXPOSE 3002

CMD ["npm", "start"]