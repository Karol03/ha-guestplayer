/* Local icon geometry from Lucide. License below.
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

*/

const ICONS = {
  "activity": "<path d=\"M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2\"/>",
  "audio-lines": "<path d=\"M2 10v3\"/><path d=\"M6 6v11\"/><path d=\"M10 3v18\"/><path d=\"M14 8v7\"/><path d=\"M18 5v13\"/><path d=\"M22 10v3\"/>",
  "headphones": "<path d=\"M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3\"/>",
  "x": "<path d=\"M18 6 6 18\"/><path d=\"m6 6 12 12\"/>",
  "smartphone": "<rect width=\"14\" height=\"20\" x=\"5\" y=\"2\" rx=\"2\" ry=\"2\"/><path d=\"M12 18h.01\"/>",
  "laptop": "<path d=\"M18 5a2 2 0 0 1 2 2v8.526a2 2 0 0 0 .212.897l1.068 2.127a1 1 0 0 1-.9 1.45H3.62a1 1 0 0 1-.9-1.45l1.068-2.127A2 2 0 0 0 4 15.526V7a2 2 0 0 1 2-2z\"/><path d=\"M20.054 15.987H3.946\"/>",
  "tablet": "<rect width=\"16\" height=\"20\" x=\"4\" y=\"2\" rx=\"2\" ry=\"2\"/><line x1=\"12\" x2=\"12.01\" y1=\"18\" y2=\"18\"/>",
  "ellipsis": "<circle cx=\"12\" cy=\"12\" r=\"1\"/><circle cx=\"19\" cy=\"12\" r=\"1\"/><circle cx=\"5\" cy=\"12\" r=\"1\"/>",
  "plus": "<path d=\"M5 12h14\"/><path d=\"M12 5v14\"/>"
};

"use strict";

// Mockup only: replace this data and the action handlers with authenticated
// backend calls when integrating the panel with Home Assistant.
const root = document.getElementById("gp-admin-minimal");
const $ = (selector) => root.querySelector(selector);
const dialog = $("#gp-dialog");
const content = $("#gp-dialog-content");

const permissions = [
    "Playback control",
    "Track navigation",
    "Seek",
    "Volume",
    "Search",
    "Add to queue",
    "Queue visibility",
    "Reorder queue",
    "Remove items and clear queue",
];

const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[c]);

// Icons are embedded locally, with no external packages or CDN.
function icon(name) {
    return '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" ' +
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" ' +
        'stroke-linejoin="round" aria-hidden="true">' +
        (ICONS[name] ?? "") + "</svg>";
}
function refreshIcons() {
    root.querySelectorAll("i[data-lucide]").forEach((el) => {
        el.outerHTML = icon(el.dataset.lucide);
    });
}

function localDateTime(date) {
    const pad = (n) => String(n).padStart(2, "0");
    return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" +
        pad(date.getDate()) + "T" + pad(date.getHours()) + ":" + pad(date.getMinutes());
}
const now = new Date();
const shift = (hours) => localDateTime(new Date(now.getTime() + hours * 3600000));
const fullDate = (value) => new Date(value).toLocaleString("en-GB", {
    year: "numeric", month: "short", day: "2-digit",
    hour: "2-digit", minute: "2-digit",
});
const shortDate = (value) => value.slice(8, 10) + "." + value.slice(5, 7) + " " + value.slice(11, 16);

function device(name, fullName, joined, keyId, type = "smartphone", active = true) {
    return { name, fullName, joined, keyId, type, active };
}

const groups = [
    {
        id: "demo-invitation-1",
        start: shift(-9),
        end: shift(15),
        limit: 8,
        privileges: [0, 1, 3, 4, 5, 6].map((i) => permissions[i]),
        devices: [
            device("Galaxy S24", "Samsung Galaxy S24 · Android · Chrome", shift(-8.8), "demo-01"),
            device("iPhone 15", "Apple iPhone 15 · iOS · Safari", shift(-8.7), "demo-02"),
            device("Pixel 8", "Google Pixel 8 · Android · Chrome", shift(-8.6), "demo-03"),
            device("Unknown Android", "Unknown device · Android · Firefox", shift(-8.5), "demo-04"),
            device("iPhone 13", "Apple iPhone 13 · iOS · Safari", shift(-8.4), "demo-05"),
        ],
    },
    {
        id: "demo-invitation-2",
        start: shift(-2),
        end: shift(22),
        limit: 16,
        privileges: [0, 3, 4, 5, 6].map((i) => permissions[i]),
        devices: [
            device("Galaxy A55", "Samsung Galaxy A55 · Android · Chrome", shift(-1.9), "demo-06"),
            device("MacBook", "Apple MacBook · macOS · Safari", shift(-1.8), "demo-07", "laptop"),
            device("Pixel 9", "Google Pixel 9 · Android · Chrome", shift(-1.7), "demo-08"),
            device("iPhone 16", "Apple iPhone 16 · iOS · Safari", shift(-1.6), "demo-09"),
            device("iPad Air", "Apple iPad Air · iPadOS · Safari", shift(-1.5), "demo-10", "tablet"),
            device("Galaxy S23", "Samsung Galaxy S23 · Android · Chrome", shift(-1.4), "demo-11", "smartphone", false),
            device("iPhone 14", "Apple iPhone 14 · iOS · Safari", shift(-1.3), "demo-12"),
            device("OnePlus 12", "OnePlus 12 · Android · Chrome", shift(-1.2), "demo-13"),
            device("Pixel 7", "Google Pixel 7 · Android · Chrome", shift(-1.1), "demo-14"),
        ],
    },
];

const health = {
    service: "ok",
    music_assistant: {
        status: "connected",
        last_synced_at: new Date(now.getTime() - 4000).toISOString(),
        updated_at: now.toISOString(),
    },
};
let guestPlayerEnabled = true;

function updateHealth() {
    const healthy = health.service === "ok" && health.music_assistant.status === "connected";
    $("#gp-health-dot").classList.toggle("error", !healthy);
    $("#gp-health").setAttribute("aria-label", healthy ? "Health check: operational" : "Health check: error");
}

function invitationStatus(group) {
    const currentTime = Date.now();
    if (new Date(group.end).getTime() < currentTime) return "Expired";
    if (new Date(group.start).getTime() > currentTime) return "Scheduled";
    if (group.devices.length >= group.limit) return "Full";
    return "Active";
}

function renderDevice(d, groupIndex, deviceIndex) {
    return `
        <button type="button" class="gp-device ${d.active ? "" : "blocked"}"
            data-do="device" data-group="${groupIndex}" data-device="${deviceIndex}"
            aria-label="${escapeHtml(d.name)}, ${d.active ? "active" : "blocked"}"
            title="${escapeHtml(d.fullName)}">
            <span class="gp-device-dot"></span>
            ${icon(d.type)}
            <span class="gp-device-name">${escapeHtml(d.name)}</span>
        </button>
    `;
}

function renderInvitation(group, groupIndex) {
    const tiles = group.devices.length
        ? group.devices.slice(0, 16).map((d, i) => renderDevice(d, groupIndex, i)).join("")
        : '<div class="gp-empty">Waiting for devices to join</div>';

    return `
        <article class="gp-group">
            <div class="gp-invite-line">
                <span title="${escapeHtml(fullDate(group.start))}">${escapeHtml(shortDate(group.start))}</span>
                <span class="gp-inline-arrow">→</span>
                <span title="${escapeHtml(fullDate(group.end))}">${escapeHtml(shortDate(group.end))}</span>
                <span class="gp-inline-members" aria-label="${group.devices.length} of ${group.limit} members">
                    ${group.devices.length}/${group.limit}
                </span>
                <button type="button" class="gp-invite-more" data-do="invitation"
                    data-group="${groupIndex}" aria-label="Invitation details">
                    ${icon("ellipsis")}
                </button>
            </div>
            <div class="gp-device-grid" aria-label="Joined devices">${tiles}</div>
        </article>
    `;
}

function render() {
    $("#gp-groups").innerHTML = groups.map(renderInvitation).join("") + `
        <button type="button" class="gp-new" data-do="create">
            <span class="gp-plus">${icon("plus")}</span>
            <span>New invitation</span>
        </button>
    `;
}

function openDialog(title, html) {
    $("#gp-dialog-title").textContent = title;
    content.innerHTML = html;
    if (!dialog.open) dialog.showModal();
}
function closeDialog() {
    if (dialog.open) dialog.close();
}

function details(rows) {
    return '<div class="gp-detail">' + rows.map(([label, value]) => `
        <div class="gp-detail-label">${escapeHtml(label)}</div>
        <div class="gp-detail-value">${escapeHtml(value)}</div>
    `).join("") + "</div>";
}

function showDevice(groupIndex, deviceIndex) {
    const group = groups[groupIndex];
    const d = group.devices[deviceIndex];
    openDialog("Device details", `
        <div class="gp-dialog-body">
            <div class="gp-device-hero">
                <div class="gp-device-hero-icon">${icon(d.type)}</div>
                <div>
                    <div class="gp-device-hero-title">${escapeHtml(d.name)}</div>
                    <div class="gp-status ${d.active ? "" : "expired"}">
                        <span class="gp-dot"></span>${d.active ? "Active" : "Blocked"}
                    </div>
                </div>
            </div>
            ${details([
                ["Full device name", d.fullName],
                ["Joined", fullDate(d.joined)],
                ["Key ID", d.keyId],
                ["Invitation", group.id],
            ])}
        </div>
        <div class="gp-dialog-foot">
            <button type="button" class="gp-button" data-do="close">Close</button>
            <button type="button" class="gp-button ${d.active ? "danger" : "primary"}"
                data-do="toggle-device" data-group="${groupIndex}" data-device="${deviceIndex}">
                ${d.active ? "Block device" : "Unblock device"}
            </button>
        </div>
    `);
}

function showInvitation(groupIndex) {
    const group = groups[groupIndex];
    openDialog("Invitation details", `
        <div class="gp-dialog-body">
            ${details([
                ["Invitation ID", group.id],
                ["Start", fullDate(group.start)],
                ["End", fullDate(group.end)],
                ["Usage", `${group.devices.length} / ${group.limit}`],
                ["Status", invitationStatus(group)],
            ])}
            <div>
                <div class="gp-label">Permissions</div>
                <div class="gp-pill-list">
                    ${group.privileges.map((p) => `<span class="gp-pill">${escapeHtml(p)}</span>`).join("")}
                </div>
            </div>
        </div>
        <div class="gp-dialog-foot">
            <button type="button" class="gp-button danger" data-do="confirm-delete" data-group="${groupIndex}">Delete invitation</button>
            <button type="button" class="gp-button" data-do="close">Close</button>
        </div>
    `);
}

function showCreate() {
    const start = localDateTime(new Date());
    const end = localDateTime(new Date(Date.now() + 86400000));
    openDialog("New invitation", `
        <form id="gp-form">
            <div class="gp-dialog-body">
                <div class="gp-fields">
                    <label class="gp-field">Start date
                        <input name="start" type="datetime-local" value="${start}" required>
                    </label>
                    <label class="gp-field">End date
                        <input name="end" type="datetime-local" value="${end}" required>
                    </label>
                </div>
                <label class="gp-field">Usage limit
                    <input name="limit" type="number" value="8" min="1" max="16" required>
                </label>
                <fieldset class="gp-privileges">
                    <legend>Permissions</legend>
                    ${permissions.map((p, i) => `
                        <label class="gp-check">
                            <input type="checkbox" name="permission" value="${i}" ${[0, 4, 5, 6].includes(i) ? "checked" : ""}>
                            ${escapeHtml(p)}
                        </label>
                    `).join("")}
                </fieldset>
                <div class="gp-error" id="gp-error" role="alert" hidden></div>
            </div>
            <div class="gp-dialog-foot">
                <button type="button" class="gp-button" data-do="close">Cancel</button>
                <button type="submit" class="gp-button primary">Generate invitation</button>
            </div>
        </form>
    `);

    $("#gp-form").addEventListener("submit", (event) => {
        event.preventDefault();
        const form = new FormData(event.target);
        const start = form.get("start");
        const end = form.get("end");
        const limit = Number(form.get("limit"));
        const selected = form.getAll("permission").map((n) => permissions[Number(n)]).filter(Boolean);
        const error = $("#gp-error");

        let message = "";
        if (!selected.length) message = "Select at least one permission.";
        else if (!(new Date(end) > new Date(start))) message = "End date must be after start date.";
        else if (!Number.isInteger(limit) || limit < 1 || limit > 16) message = "Choose a usage limit from 1 to 16.";

        if (message) {
            error.textContent = message;
            error.hidden = false;
            return;
        }

        // Local demonstration ID, not an actual or usable invitation credential.
        groups.push({
            id: "demo-" + (globalThis.crypto?.randomUUID?.() ?? Date.now()),
            start, end, limit,
            privileges: selected,
            devices: [],
        });
        closeDialog();
        render();
    });
}

function showDeleteConfirmation(groupIndex) {
    openDialog("Delete invitation?", `
        <div class="gp-dialog-body">Remove this invitation and its associated devices from the preview?</div>
        <div class="gp-dialog-foot">
            <button type="button" class="gp-button" data-do="invitation" data-group="${groupIndex}">Cancel</button>
            <button type="button" class="gp-button danger" data-do="delete" data-group="${groupIndex}">Delete</button>
        </div>
    `);
}

// One delegated listener covers cards and dialog actions, including new groups.
root.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-do]");
    if (!button) return;
    const i = Number(button.dataset.group);
    const j = Number(button.dataset.device);

    switch (button.dataset.do) {
        case "create": showCreate(); break;
        case "device": showDevice(i, j); break;
        case "invitation": showInvitation(i); break;
        case "toggle-device":
            groups[i].devices[j].active = !groups[i].devices[j].active;
            render();
            showDevice(i, j);
            break;
        case "confirm-delete": showDeleteConfirmation(i); break;
        case "delete":
            groups.splice(i, 1);
            closeDialog();
            render();
            break;
        case "close": closeDialog(); break;
    }
});

$("#gp-close").addEventListener("click", closeDialog);
dialog.addEventListener("click", (event) => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom) closeDialog();
});
$("#gp-health").addEventListener("click", () => {
    openDialog("Health check", `
        <div class="gp-dialog-body"><pre>${escapeHtml(JSON.stringify(health, null, 2))}</pre></div>
        <div class="gp-dialog-foot">
            <button type="button" class="gp-button" data-do="close">Close</button>
        </div>
    `);
});
$("#gp-toggle").addEventListener("click", () => {
    guestPlayerEnabled = !guestPlayerEnabled;
    $("#gp-toggle").setAttribute("aria-checked", String(guestPlayerEnabled));
    $("#gp-switch-text").textContent = guestPlayerEnabled
        ? "Guests can use the player"
        : "Guest access is disabled";
});

refreshIcons();
updateHealth();
render();
