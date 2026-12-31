/** @odoo-module **/

import { Component, onMounted, onWillStart, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class AxpsTimerSystray extends Component {
    static template = "axs_project_suite.TimerSystray";
    props = useProps();

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.state = proxy({ enabled: false, running: false, task: "", project: "", taskId: false, elapsed: 0 });
        this.offset = 0;
        this.startMs = 0;
        this.onUiUpdated = () => this.refresh();
        onWillStart(() => this.refresh());
        onMounted(() => {
            this.tick = setInterval(() => this.updateElapsed(), 1000);
            this.poll = setInterval(() => !document.hidden && this.refresh(), 60000);
            this.env.bus.addEventListener("ACTION_MANAGER:UI-UPDATED", this.onUiUpdated);
        });
        onWillUnmount(() => {
            clearInterval(this.tick);
            clearInterval(this.poll);
            this.env.bus.removeEventListener("ACTION_MANAGER:UI-UPDATED", this.onUiUpdated);
        });
    }

    parse(value) {
        return Date.parse(value.replace(" ", "T") + "Z");
    }

    async refresh() {
        const data = await this.orm.call("axps.task.timer", "get_running", []);
        this.state.enabled = data.enabled;
        this.state.running = data.running;
        if (data.running) {
            // align with the server clock
            this.offset = this.parse(data.now) - Date.now();
            this.startMs = this.parse(data.start);
            Object.assign(this.state, { task: data.task, project: data.project, taskId: data.task_id });
        }
        this.updateElapsed();
    }

    updateElapsed() {
        this.state.elapsed = this.state.running ? Math.max(0, Date.now() + this.offset - this.startMs) : 0;
    }

    get clock() {
        const total = Math.floor(this.state.elapsed / 1000);
        const pad = (n) => String(n).padStart(2, "0");
        return `${pad(Math.floor(total / 3600))}:${pad(Math.floor((total % 3600) / 60))}:${pad(total % 60)}`;
    }

    openTask() {
        this.actionService.doAction({
            type: "ir.actions.act_window", res_model: "project.task", res_id: this.state.taskId,
            views: [[false, "form"]], target: "current",
        });
    }

    async stop(ev) {
        ev.stopPropagation();
        const action = await this.orm.call("project.task", "action_axps_timer_stop", [[this.state.taskId]]);
        this.actionService.doAction(action, { onClose: () => this.refresh() });
    }
}

registry.category("systray").add("axs_project_suite.timer", { Component: AxpsTimerSystray }, { sequence: 30 });
