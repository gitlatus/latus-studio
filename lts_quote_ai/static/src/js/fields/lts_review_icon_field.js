import { Component, t, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { usePopover } from "@web/core/popover/popover_hook";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

/** Why the line needs a manual check, and a button to mark it as checked. */
export class LtsReviewPopover extends Component {
    static template = "lts_quote_ai.ReviewPopover";
    props = useProps({
        note: t.string().optional(""),
        readonly: t.boolean().optional(true),
        onChecked: t.function().optional(),
        close: t.function().optional(),
    });

    onClickChecked() {
        this.props.onChecked();
        this.props.close();
    }
}

/**
 * An orange attention icon on a line that Claude or Odoo marked for a manual check, nothing on the other lines.
 * Clicking it shows the review note.
 */
export class LtsReviewIconField extends Component {
    static template = "lts_quote_ai.ReviewIconField";
    props = useProps({ ...standardFieldProps });

    setup() {
        this.popover = usePopover(LtsReviewPopover, { position: "bottom-start", closeOnClickAway: true });
    }

    get toReview() {
        return this.props.record.data[this.props.name];
    }

    get note() {
        return this.props.record.data.lts_quote_ai_review_note || "";
    }

    get title() {
        return this.note || _t("To review");
    }

    onClick(ev) {
        if (this.popover.isOpen) {
            // a click on the icon is not a click away for the popover: clicking it again closes it
            this.popover.close();
            return;
        }
        this.popover.open(ev.currentTarget, {
            note: this.note,
            readonly: this.props.readonly,
            onChecked: () => this.props.record.update({ [this.props.name]: false }),
        });
    }
}

export const ltsReviewIconField = {
    component: LtsReviewIconField,
    displayName: _t("Review"),
    supportedTypes: ["boolean"],
    // as boolean_toggle: a line of the list can be marked as checked without being in edition
    extractProps(_, dynamicInfo) {
        return { readonly: dynamicInfo.readonly };
    },
    // what the popover shows: loaded with the line, without a column of its own in the list
    fieldDependencies: [{ name: "lts_quote_ai_review_note", type: "char" }],
};

registry.category("fields").add("lts_review_icon", ltsReviewIconField);
