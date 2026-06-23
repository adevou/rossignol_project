FROM cloudflare/cloudflared:latest AS cloudflared-bin

FROM alpine:3.19
RUN apk add --no-cache ca-certificates
COPY --from=cloudflared-bin /usr/local/bin/cloudflared /usr/local/bin/cloudflared
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/bin/sh", "/entrypoint.sh"]