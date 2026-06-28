/** @odoo-module **/

import { Component, useState, onMounted, onWillUnmount, useRef } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const NODE_W = 240;
const NODE_H = 120;
const CANVAS_W = 4000;
const CANVAS_H = 3000;
const DRAFT_PREFIX = "swf_flow_draft_";
const LAST_FLOW_KEY = "swf_last_flow_id";
const PERSIST_DEBOUNCE_MS = 400;

let tempId = -1;
function nextTempId() {
    tempId -= 1;
    return tempId;
}

function stepTypeMap(stepTypes) {
    const map = {};
    for (const st of stepTypes || []) {
        map[st.type] = st;
    }
    return map;
}

function draftKey(flowId) {
    return `${DRAFT_PREFIX}${flowId}`;
}

export class FlowEditor extends Component {
    static template = "sedana_whatsapp_flow.FlowEditor";
    static props = ["action", "actionId", "className", "globalState"];

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.actionService = useService("action");
        this.canvasRef = useRef("canvas");

        this.flowId = this._resolveFlowId();
        this._persistTimer = null;
        this._onBeforeUnload = (ev) => this._handleBeforeUnload(ev);

        this.state = useState({
            loading: true,
            saving: false,
            draftRestored: false,
            flow: { id: this.flowId, name: "", code: "", version: "1.0.0", client_code: "ROSSIGNOL" },
            stepTypes: [],
            actionCodes: [],
            sessionStates: [],
            clientVenue: {
                client_id: false,
                code: "ROSSIGNOL",
                name: "",
                venue_latitude: 0,
                venue_longitude: 0,
                venue_address: "",
                venue_maps_url: "",
            },
            travelTest: { origin_lat: "", origin_lng: "", result: null, loading: false },
            steps: [],
            transitions: [],
            selectedStepId: null,
            selectedTransitionId: null,
            connectMode: false,
            connectFromId: null,
            zoom: 1,
            panX: 0,
            panY: 0,
            validation: "",
            dirty: false,
        });

        this._drag = null;
        this._pan = null;

        onMounted(() => {
            window.addEventListener("beforeunload", this._onBeforeUnload);
            this.loadFlow();
        });
        onWillUnmount(() => {
            this._flushDraft();
            this._clearPersistTimer();
            window.removeEventListener("beforeunload", this._onBeforeUnload);
            this._cleanupListeners();
        });
    }

    _resolveFlowId() {
        const action = this.props.action || {};
        const ctx = action.context || {};
        const params = action.params || {};
        const global = this.props.globalState || {};
        const fromContext = ctx.active_id || params.flow_id || global.flowId;
        if (fromContext) {
            sessionStorage.setItem(LAST_FLOW_KEY, String(fromContext));
            return fromContext;
        }
        const stored = sessionStorage.getItem(LAST_FLOW_KEY);
        return stored ? parseInt(stored, 10) : null;
    }

    _serializeDraft() {
        return {
            flowId: this.flowId,
            savedAt: Date.now(),
            dirty: this.state.dirty,
            flow: { ...this.state.flow },
            clientVenue: { ...this.state.clientVenue },
            steps: this.state.steps,
            transitions: this.state.transitions,
            selectedStepId: this.state.selectedStepId,
            selectedTransitionId: this.state.selectedTransitionId,
            zoom: this.state.zoom,
            panX: this.state.panX,
            panY: this.state.panY,
        };
    }

    _persistDraft() {
        if (!this.flowId) {
            return;
        }
        try {
            const payload = this._serializeDraft();
            sessionStorage.setItem(draftKey(this.flowId), JSON.stringify(payload));
            sessionStorage.setItem(LAST_FLOW_KEY, String(this.flowId));
        } catch (_error) {
            // sessionStorage plein ou indisponible - ignorer silencieusement
        }
    }

    _schedulePersist() {
        this._clearPersistTimer();
        this._persistTimer = setTimeout(() => this._persistDraft(), PERSIST_DEBOUNCE_MS);
    }

    _flushDraft() {
        this._clearPersistTimer();
        if (this.state.dirty) {
            this._persistDraft();
        }
    }

    _clearPersistTimer() {
        if (this._persistTimer) {
            clearTimeout(this._persistTimer);
            this._persistTimer = null;
        }
    }

    _loadDraft(flowId) {
        if (!flowId) {
            return null;
        }
        try {
            const raw = sessionStorage.getItem(draftKey(flowId));
            if (!raw) {
                return null;
            }
            return JSON.parse(raw);
        } catch (_error) {
            return null;
        }
    }

    _clearDraft() {
        if (!this.flowId) {
            return;
        }
        sessionStorage.removeItem(draftKey(this.flowId));
    }

    _applyDraft(draft) {
        this.state.flow = draft.flow || this.state.flow;
        this.state.clientVenue = draft.clientVenue || this.state.clientVenue;
        this.state.steps = draft.steps || [];
        this.state.transitions = draft.transitions || [];
        this.state.selectedStepId = draft.selectedStepId ?? null;
        this.state.selectedTransitionId = draft.selectedTransitionId ?? null;
        this.state.zoom = draft.zoom ?? 1;
        this.state.panX = draft.panX ?? 0;
        this.state.panY = draft.panY ?? 0;
        this.state.dirty = true;
        this.state.draftRestored = true;
    }

    _handleBeforeUnload(ev) {
        if (!this.state.dirty) {
            return;
        }
        this._persistDraft();
        ev.preventDefault();
        ev.returnValue = "";
    }

    getGlobalState() {
        this._flushDraft();
        return {
            flowId: this.flowId,
            dirty: this.state.dirty,
        };
    }

    _cleanupListeners() {
        window.removeEventListener("mousemove", this._onMouseMove);
        window.removeEventListener("mouseup", this._onMouseUp);
    }

    get canvasWidth() {
        return CANVAS_W;
    }

    get canvasHeight() {
        return CANVAS_H;
    }

    get canvasTransformStyle() {
        const { zoom, panX, panY } = this.state;
        return `transform: translate(${panX}px, ${panY}px) scale(${zoom}); transform-origin: 0 0;`;
    }

    get selectedStep() {
        return this.state.steps.find((s) => s.id === this.state.selectedStepId) || null;
    }

    get selectedTransition() {
        return this.state.transitions.find((t) => t.id === this.state.selectedTransitionId) || null;
    }

    get edgePaths() {
        const stepById = Object.fromEntries(this.state.steps.map((s) => [s.id, s]));
        return this.state.transitions
            .map((t) => {
                const from = stepById[t.from_step_id];
                const to = stepById[t.to_step_id];
                if (!from || !to) {
                    return null;
                }
                const x1 = from.pos_x + NODE_W;
                const y1 = from.pos_y + NODE_H / 2;
                const x2 = to.pos_x;
                const y2 = to.pos_y + NODE_H / 2;
                const cx = (x1 + x2) / 2;
                const d = `M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`;
                const label = t.label || this._triggerLabel(t);
                return {
                    id: t.id,
                    d,
                    labelX: cx,
                    labelY: (y1 + y2) / 2 - 6,
                    label,
                };
            })
            .filter(Boolean);
    }

    _triggerLabel(t) {
        if (t.trigger_type === "digit" || t.trigger_type === "keyword") {
            return t.trigger_value || t.trigger_type;
        }
        const labels = {
            any: "•",
            regex: "/…/",
            action_ok: "OK",
            action_fail: "KO",
            default: "défaut",
        };
        return labels[t.trigger_type] || t.trigger_type;
    }

    stepTypeColor(type) {
        const map = stepTypeMap(this.state.stepTypes);
        return (map[type] && map[type].color) || "#64748b";
    }

    stepTypeIcon(type) {
        const map = stepTypeMap(this.state.stepTypes);
        return (map[type] && map[type].icon) || "fa-circle";
    }

    actionLabel(code) {
        const act = this.state.actionCodes.find((a) => a.code === code);
        return act ? act.label : code;
    }

    nodeClass(step) {
        return {
            "swf-node--selected": this.state.selectedStepId === step.id,
            "swf-node--connect-source": this.state.connectFromId === step.id,
        };
    }

    nodeStyle(step) {
        return `left:${step.pos_x}px;top:${step.pos_y}px;width:${NODE_W}px;`;
    }

    async loadFlow() {
        if (!this.flowId) {
            this.state.loading = false;
            this.notification.add(
                "Parcours introuvable après actualisation. Rouvrez l'éditeur depuis la fiche du parcours.",
                { type: "danger" }
            );
            return;
        }

        this.state.loading = true;
        try {
            const data = await this.orm.call("sedana.wa.flow", "get_editor_data", [[this.flowId]]);
            const draft = this._loadDraft(this.flowId);
            if (draft && draft.dirty) {
                this.state.stepTypes = data.step_types || [];
                this.state.actionCodes = data.action_codes || [];
                this.state.sessionStates = data.session_states || [];
                if (!draft.clientVenue) {
                    this.state.clientVenue = data.client_venue || this.state.clientVenue;
                }
                this._applyDraft(draft);
                this.notification.add(
                    "Brouillon local restauré - pensez à enregistrer vos modifications.",
                    { type: "warning", sticky: false }
                );
            } else {
                this._applyData(data);
            }
        } catch (error) {
            const draft = this._loadDraft(this.flowId);
            if (draft && draft.dirty) {
                this._applyDraft(draft);
                this.notification.add(
                    "Serveur indisponible - brouillon local restauré.",
                    { type: "warning" }
                );
            } else {
                this.notification.add(error.message || "Impossible de charger le parcours.", { type: "danger" });
            }
        } finally {
            this.state.loading = false;
        }
    }

    _applyData(data) {
        this.state.flow = data.flow;
        this.state.stepTypes = data.step_types || [];
        this.state.actionCodes = data.action_codes || [];
        this.state.sessionStates = data.session_states || [];
        this.state.clientVenue = data.client_venue || this.state.clientVenue;
        this.state.steps = data.steps || [];
        this.state.transitions = data.transitions || [];
        this.state.dirty = false;
        this.state.draftRestored = false;
        this._clearDraft();
    }

    markDirty() {
        this.state.dirty = true;
        this.state.draftRestored = false;
        this._schedulePersist();
    }

    selectStep(stepId) {
        this.state.selectedStepId = stepId;
        this.state.selectedTransitionId = null;
        if (this.state.connectMode && this.state.connectFromId && this.state.connectFromId !== stepId) {
            this._createTransition(this.state.connectFromId, stepId);
            this.state.connectFromId = null;
            this.state.connectMode = false;
        }
        this._schedulePersist();
    }

    openStepEditor(stepId) {
        this.state.connectMode = false;
        this.state.connectFromId = null;
        this.selectStep(stepId);
    }

    selectTransition(transId) {
        this.state.selectedTransitionId = transId;
        this.state.selectedStepId = null;
        this._schedulePersist();
    }

    patchStep(field, value) {
        const step = this.selectedStep;
        if (!step) return;
        step[field] = value;
        this.markDirty();
    }

    patchTransition(field, value) {
        const trans = this.selectedTransition;
        if (!trans) return;
        trans[field] = value;
        this.markDirty();
    }

    patchOutbound(msgId, field, value) {
        const step = this.selectedStep;
        if (!step) return;
        const msg = step.outbound_ids.find((m) => m.id === msgId);
        if (!msg) return;
        msg[field] = value;
        this.markDirty();
    }

    patchClientVenue(field, value) {
        this.state.clientVenue[field] = value;
        this.markDirty();
    }

    get venueConfigured() {
        const v = this.state.clientVenue;
        return Boolean(v.venue_latitude && v.venue_longitude);
    }

    async onPreviewTravel() {
        const { origin_lat, origin_lng } = this.state.travelTest;
        if (!origin_lat || !origin_lng) {
            this.notification.add("Saisissez les coordonnées de départ pour le test.", {
                type: "warning",
            });
            return;
        }
        this.state.travelTest.loading = true;
        this.state.travelTest.result = null;
        try {
            const result = await this.orm.call(
                "sedana.wa.flow",
                "preview_travel_duration",
                [[this.flowId]],
                { origin_lat, origin_lng, lang: "fr" }
            );
            this.state.travelTest.result = result;
            if (!result.ok) {
                this.notification.add(result.error || "Calcul impossible.", { type: "danger" });
            }
        } catch (error) {
            this.notification.add(error.message || "Erreur OSRM.", { type: "danger" });
        } finally {
            this.state.travelTest.loading = false;
        }
    }

    addStep(stepType) {
        const count = this.state.steps.length;
        const col = count % 4;
        const row = Math.floor(count / 4);
        const stype = stepTypeMap(this.state.stepTypes)[stepType] || { label: stepType };
        const step = {
            id: nextTempId(),
            key: `${stepType}_${count + 1}`,
            name: stype.label || stepType,
            step_type: stepType,
            session_state: "",
            action_code: "none",
            pos_x: 80 + col * 280,
            pos_y: 80 + row * 160,
            notes: "",
            input_mode: stepType === "menu" ? "digit" : "text",
            wait_for_input: stepType !== "message" && stepType !== "action",
            outbound_ids: [],
        };
        this.state.steps.push(step);
        this.state.selectedStepId = step.id;
        this.markDirty();
    }

    deleteStep(stepId) {
        this.state.steps = this.state.steps.filter((s) => s.id !== stepId);
        this.state.transitions = this.state.transitions.filter(
            (t) => t.from_step_id !== stepId && t.to_step_id !== stepId
        );
        if (this.state.selectedStepId === stepId) {
            this.state.selectedStepId = null;
        }
        this.markDirty();
    }

    addOutbound() {
        const step = this.selectedStep;
        if (!step) return;
        step.outbound_ids.push({
            id: nextTempId(),
            sequence: (step.outbound_ids.length + 1) * 10,
            lang: "",
            msg_type: "text",
            body: "",
            buttons_json: "[]",
            carousel_json: "[]",
            cta_url: "",
            cta_label: "",
            image_url: "",
            caption: "",
            location_latitude: 0,
            location_longitude: 0,
            location_name: "",
            location_address: "",
        });
        this.markDirty();
    }

    deleteOutbound(msgId) {
        const step = this.selectedStep;
        if (!step) return;
        step.outbound_ids = step.outbound_ids.filter((m) => m.id !== msgId);
        this.markDirty();
    }

    toggleConnectMode() {
        this.state.connectMode = !this.state.connectMode;
        this.state.connectFromId = null;
    }

    startConnect(stepId) {
        this.state.connectMode = true;
        this.state.connectFromId = stepId;
        this.state.selectedStepId = stepId;
        this.notification.add("Cliquez sur l'étape de destination.", { type: "info" });
    }

    _createTransition(fromId, toId) {
        if (fromId === toId) return;
        const exists = this.state.transitions.some(
            (t) => t.from_step_id === fromId && t.to_step_id === toId
        );
        if (exists) {
            this.notification.add("Cette liaison existe déjà.", { type: "warning" });
            return;
        }
        const fromStep = this.state.steps.find((s) => s.id === fromId);
        const trigger_type = fromStep && fromStep.step_type === "menu" ? "digit" : "any";
        const trans = {
            id: nextTempId(),
            from_step_id: fromId,
            to_step_id: toId,
            label: "",
            trigger_type,
            trigger_value: fromStep && fromStep.step_type === "menu" ? String(this._menuDigit(fromId)) : "",
            condition_expr: "",
            branch: "default",
            sequence: 10,
        };
        this.state.transitions.push(trans);
        this.state.selectedTransitionId = trans.id;
        this.markDirty();
    }

    _menuDigit(fromId) {
        return this.state.transitions.filter((t) => t.from_step_id === fromId).length + 1;
    }

    deleteSelectedTransition() {
        const id = this.state.selectedTransitionId;
        if (!id) return;
        this.state.transitions = this.state.transitions.filter((t) => t.id !== id);
        this.state.selectedTransitionId = null;
        this.markDirty();
    }

    onNodeDragStart(ev, step) {
        if (ev.button !== 0) return;
        this._drag = {
            stepId: step.id,
            startX: ev.clientX,
            startY: ev.clientY,
            origX: step.pos_x,
            origY: step.pos_y,
        };
        window.addEventListener("mousemove", this._onMouseMove);
        window.addEventListener("mouseup", this._onMouseUp);
    }

    onCanvasPanStart(ev) {
        if (ev.button !== 0 || ev.target.closest(".swf-node")) return;
        this._pan = { startX: ev.clientX, startY: ev.clientY, origX: this.state.panX, origY: this.state.panY };
        window.addEventListener("mousemove", this._onMouseMove);
        window.addEventListener("mouseup", this._onMouseUp);
    }

    _onMouseMove = (ev) => {
        if (this._drag) {
            const dx = (ev.clientX - this._drag.startX) / this.state.zoom;
            const dy = (ev.clientY - this._drag.startY) / this.state.zoom;
            const step = this.state.steps.find((s) => s.id === this._drag.stepId);
            if (step) {
                step.pos_x = Math.max(0, this._drag.origX + dx);
                step.pos_y = Math.max(0, this._drag.origY + dy);
                this.markDirty();
            }
        } else if (this._pan) {
            this.state.panX = this._pan.origX + (ev.clientX - this._pan.startX);
            this.state.panY = this._pan.origY + (ev.clientY - this._pan.startY);
            this._schedulePersist();
        }
    };

    _onMouseUp = () => {
        this._drag = null;
        this._pan = null;
        this._cleanupListeners();
        this._flushDraft();
    };

    onCanvasWheel(ev) {
        const delta = ev.deltaY > 0 ? -0.08 : 0.08;
        this.zoom(delta);
    }

    zoom(delta) {
        this.state.zoom = Math.min(2, Math.max(0.4, this.state.zoom + delta));
        this._schedulePersist();
    }

    resetZoom() {
        this.state.zoom = 1;
        this.state.panX = 0;
        this.state.panY = 0;
        this._schedulePersist();
    }

    onToggleEngine(ev) {
        this.state.flow.use_flow_engine = ev.target.checked;
        this.markDirty();
    }

    async onValidate() {
        try {
            const result = await this.orm.call("sedana.wa.flow", "validate_flow", [[this.flowId]]);
            this.state.validation = result.notes || "";
            this.notification.add(result.notes || "Validé", {
                type: result.valid ? "success" : "warning",
            });
        } catch (error) {
            this.notification.add(error.message, { type: "danger" });
        }
    }

    async onSave() {
        this.state.saving = true;
        try {
            const payload = {
                flow: {
                    name: this.state.flow.name,
                    version: this.state.flow.version,
                    is_published: this.state.flow.is_published,
                    use_flow_engine: this.state.flow.use_flow_engine,
                },
                client_venue: { ...this.state.clientVenue },
                steps: this.state.steps,
                transitions: this.state.transitions,
            };
            const data = await this.orm.call(
                "sedana.wa.flow",
                "save_editor_data",
                [[this.flowId]],
                { payload }
            );
            this._applyData(data);
            this.state.validation = "";
            this.notification.add("Parcours enregistré.", { type: "success" });
        } catch (error) {
            this.notification.add(error.message || "Erreur lors de l'enregistrement.", { type: "danger" });
        } finally {
            this.state.saving = false;
        }
    }

    discardDraft() {
        if (!window.confirm("Abandonner le brouillon local et recharger depuis le serveur ?")) {
            return;
        }
        this._clearDraft();
        this.state.draftRestored = false;
        this.loadFlow();
    }

    async onBack() {
        if (this.state.dirty) {
            const ok = window.confirm("Modifications non enregistrées. Quitter quand même ?");
            if (!ok) return;
            this._clearDraft();
        }
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "sedana.wa.flow",
            res_id: this.flowId,
            views: [[false, "form"]],
            target: "current",
        });
    }
}

registry.category("actions").add("sedana_whatsapp_flow_editor", FlowEditor);