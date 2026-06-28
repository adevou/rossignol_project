/** @odoo-module **/

import { Component, useState, onMounted, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { useService } from "@web/core/utils/hooks";

const POLL_QR_MS = 8000;
const POLL_CODE_MS = 12000;

export class BaileysLinkPanelField extends Component {
    static template = "sedana_baileys.BaileysLinkPanelField";

    static props = {
        ...standardFieldProps,
    };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({
            activeTab: "qr",
            loading: false,
            connected: false,
            connectedPhone: "",
            message: "",
            qrPending: false,
            qrDataUrl: null,
            linkPhone: "",
            pairingCode: "",
            pairingCodeFormatted: "",
            pairingPhone: "",
            error: null,
            lastError: "",
            linkMode: "qr",
        });
        this.pollTimer = null;

        onMounted(async () => {
            this._bootstrapFromRecord();
            await this._bootstrapSession();
            this.refreshStatus({ silent: true });
            this._startPolling();
        });

        onWillUnmount(() => {
            this._stopPolling();
        });
    }

    _bootstrapFromRecord() {
        const data = this.props.record.data;
        this.state.linkPhone = data.link_phone || "";
        this.state.connected = !!data.status_connected;
        this.state.connectedPhone = data.status_phone || "";
        this.state.message = data.status_message || "";
        this.state.qrPending = !!data.status_qr_pending;
        this.state.qrDataUrl = data.qr_data_url || null;
        this.state.pairingCode = data.pairing_code || "";
        if (this.state.pairingCode) {
            this.state.pairingCodeFormatted = this._formatPairingCode(this.state.pairingCode);
        }
    }

    async _bootstrapSession() {
        const { service_url, api_key } = this._credentials();
        if (!service_url || this.state.connected) {
            return;
        }
        try {
            const result = await this.orm.call(
                "sedana.baileys.settings",
                "panel_bootstrap",
                [],
                { service_url, api_key }
            );
            if (result.bootstrapped) {
                this._applyPayload(result);
                await this._syncRecord(result);
            }
        } catch (_error) {
            // Le polling reprendra via refreshStatus.
        }
    }

    _formatPairingCode(code) {
        const cleaned = String(code || "").replace(/-/g, "").trim().toUpperCase();
        if (cleaned.length >= 8) {
            return `${cleaned.slice(0, 4)}-${cleaned.slice(4, 8)}`;
        }
        return cleaned;
    }

    _credentials() {
        const data = this.props.record.data;
        return {
            service_url: data.service_url || "",
            api_key: data.api_key || "",
            link_phone: this.state.linkPhone || data.link_phone || "",
        };
    }

    async _syncRecord(payload) {
        await this.props.record.update({
            status_connected: payload.connected,
            status_phone: payload.connected_phone,
            status_qr_pending: payload.qr_pending,
            status_message: payload.message,
            qr_data_url: payload.qr_data_url,
            pairing_code: payload.pairing_code,
            link_phone: payload.pairing_phone || this.state.linkPhone,
        });
    }

    _applyPayload(payload) {
        this.state.connected = !!payload.connected;
        this.state.connectedPhone = payload.connected_phone || "";
        this.state.message = payload.message || "";
        this.state.qrPending = !!payload.qr_pending;
        this.state.qrDataUrl = payload.qr_data_url || null;
        this.state.pairingCode = payload.pairing_code || "";
        this.state.pairingCodeFormatted = payload.pairing_code_formatted || this._formatPairingCode(this.state.pairingCode);
        this.state.pairingPhone = payload.pairing_phone || "";
        this.state.linkMode = payload.link_mode || "qr";
        this.state.lastError = payload.last_error || "";
        if (payload.pairing_phone) {
            this.state.linkPhone = payload.pairing_phone;
        }
        this.state.error = null;
    }

    _stopPolling() {
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
        }
    }

    _startPolling() {
        this._stopPolling();
        this.pollTimer = setInterval(() => {
            if (this.state.connected) {
                this._stopPolling();
                return;
            }
            if (this.state.activeTab === "code" && this.state.pairingCodeFormatted) {
                return;
            }
            this.refreshStatus({ silent: true });
        }, this.state.activeTab === "code" ? POLL_CODE_MS : POLL_QR_MS);
    }

    async refreshStatus({ silent = false } = {}) {
        const { service_url, api_key, link_phone } = this._credentials();
        if (!service_url) {
            this.state.error = "URL du service WhatsApp Pro manquante.";
            return;
        }

        this.state.loading = true;
        try {
            const payload = await this.orm.call(
                "sedana.baileys.settings",
                "panel_fetch_state",
                [],
                {
                    service_url,
                    api_key,
                    link_phone,
                    link_mode: this.state.activeTab,
                }
            );
            this._applyPayload(payload);
            await this._syncRecord(payload);
            if (!silent) {
                this.notification.add(payload.message || "Statut actualisé", { type: "success" });
            }
        } catch (error) {
            this.state.error = error.message || "Impossible de récupérer le statut WhatsApp Pro.";
            if (!silent) {
                this.notification.add(this.state.error, { type: "danger" });
            }
        } finally {
            this.state.loading = false;
        }
    }

    setTab(tab) {
        this.state.activeTab = tab;
        this._startPolling();
    }

    setTabQr() {
        this.setTab("qr");
    }

    setTabCode() {
        this.setTab("code");
    }

    async onResetSession() {
        const { service_url, api_key } = this._credentials();
        this.state.loading = true;
        try {
            const result = await this.orm.call(
                "sedana.baileys.settings",
                "panel_reset_session",
                [],
                { service_url, api_key }
            );
            if (!result.success) {
                this.state.error = result.error || "Réinitialisation impossible";
                this.notification.add(this.state.error, { type: "danger" });
                return;
            }
            this.state.activeTab = "qr";
            this._applyPayload(result);
            await this._syncRecord(result);
            this._startPolling();
            this.notification.add("Session réinitialisée - nouveau QR en cours.", { type: "success" });
        } catch (error) {
            this.state.error = error.message || "Erreur lors de la réinitialisation.";
            this.notification.add(this.state.error, { type: "danger" });
        } finally {
            this.state.loading = false;
        }
    }

    async onRefresh() {
        await this.refreshStatus();
    }

    async onPhoneInput(ev) {
        this.state.linkPhone = ev.target.value;
        await this.props.record.update({ link_phone: this.state.linkPhone });
    }

    async onRequestPairingCode() {
        const { service_url, api_key, link_phone } = this._credentials();
        if (!link_phone) {
            this.notification.add("Saisissez le numéro WhatsApp à lier.", { type: "warning" });
            return;
        }

        this.state.loading = true;
        this.state.error = null;
        try {
            const result = await this.orm.call(
                "sedana.baileys.settings",
                "panel_request_pairing_code",
                [],
                { service_url, api_key, link_phone }
            );
            if (!result.success) {
                this.state.error = result.error || "Impossible de générer le code.";
                this.notification.add(this.state.error, { type: "danger" });
                return;
            }
            this._applyPayload(result);
            this.state.activeTab = "code";
            await this._syncRecord(result);
            this.notification.add("Code généré - saisissez-le dans WhatsApp.", { type: "success" });
        } catch (error) {
            this.state.error = error.message || "Erreur lors de la génération du code.";
            this.notification.add(this.state.error, { type: "danger" });
        } finally {
            this.state.loading = false;
        }
    }
}

registry.category("fields").add("baileys_link_panel", BaileysLinkPanelField);