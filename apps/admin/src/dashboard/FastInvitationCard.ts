import { renderInvitationQr } from "../services/invitationQr";
import { createFastInvitation, InvitationFailure, type DashboardHass } from "./ingressClient";

const qrUnavailable = "Could not render the QR code. You can still copy the invitation link.";

export class FastInvitationCard extends HTMLElement {
  #hass?: DashboardHass;
  #userId?: string;
  #addonSlug?: string;
  #active?: AbortController;
  #button = document.createElement("button");
  #status = document.createElement("p");
  #result = document.createElement("div");

  constructor() {
    super();
    const card = document.createElement("ha-card");
    const content = document.createElement("div");
    const style = document.createElement("style");
    style.textContent = `
      .content { padding: 16px; }
      button { font: inherit; padding: 8px 12px; }
      p:empty { display: none; }
      label { display: block; }
      input { box-sizing: border-box; display: block; width: 100%; }
      img { display: block; height: auto; margin-block-start: 12px; max-width: 100%; }
    `;
    content.className = "content";
    this.#button.type = "button";
    this.#button.textContent = "Generate guest invitation";
    this.#button.addEventListener("click", () => void this.#generate());
    this.#status.setAttribute("role", "status");
    content.append(this.#button, this.#status, this.#result);
    card.append(content);
    this.attachShadow({ mode: "open" }).append(style, card);
  }

  setConfig(config: { addon_slug?: string }): void {
    const slug = config?.addon_slug;
    if (typeof slug !== "string" || !/^[a-z0-9][a-z0-9_-]*$/.test(slug)) {
      this.#addonSlug = undefined;
      this.#clear();
      this.#updateAvailability();
      throw new Error("Set addon_slug to the installed GuestPlayer add-on's full slug.");
    }
    if (slug !== this.#addonSlug) this.#clear();
    this.#addonSlug = slug;
    this.#updateAvailability();
  }

  set hass(hass: DashboardHass | undefined) {
    const userId = hass?.connected ? hass.user?.id || undefined : undefined;
    if (userId !== this.#userId || hass?.connection !== this.#hass?.connection ||
        hass?.user?.is_admin !== this.#hass?.user?.is_admin) this.#clear();
    this.#hass = hass;
    this.#userId = userId;
    this.#updateAvailability();
  }

  connectedCallback(): void {
    window.addEventListener("hass-logout", this.#onLogout, true);
    window.addEventListener("pagehide", this.#onPageHide);
    this.#updateAvailability();
  }

  disconnectedCallback(): void {
    window.removeEventListener("hass-logout", this.#onLogout, true);
    window.removeEventListener("pagehide", this.#onPageHide);
    this.#clear();
    this.#updateAvailability();
  }

  #onLogout = () => { this.hass = undefined; };
  #onPageHide = () => {
    this.#clear();
    this.#updateAvailability();
  };

  #clear(): void {
    this.#active?.abort();
    this.#active = undefined;
    this.#result.replaceChildren();
    this.#status.textContent = "";
  }

  #updateAvailability(): void {
    this.#button.disabled = !this.isConnected || !this.#addonSlug || !this.#userId || !!this.#active;
    if (!this.isConnected) return;
    if (!this.#addonSlug) this.#status.textContent = "Configure the full GuestPlayer add-on slug.";
    else if (!this.#userId) {
      this.#status.textContent = "Sign in to Home Assistant to generate invitations.";
    }
  }

  async #generate(): Promise<void> {
    const hass = this.#hass;
    const userId = this.#userId;
    const slug = this.#addonSlug;
    if (!this.isConnected || this.#active || !hass || !userId || !slug) return;
    this.#clear();
    const active = this.#active = new AbortController();
    this.#updateAvailability();
    this.#status.textContent = "Generating guest invitation…";
    try {
      const { url, expiresAt } = await createFastInvitation(hass, slug, userId, active.signal);
      if (this.#active !== active) return;

      const label = document.createElement("label");
      label.textContent = "Invitation link";
      const input = document.createElement("input");
      input.readOnly = true;
      input.value = url;
      input.addEventListener("focus", () => input.select());
      label.append(input);

      const expiry = document.createElement("p");
      const time = document.createElement("time");
      time.dateTime = expiresAt;
      time.textContent = new Date(expiresAt).toLocaleString();
      expiry.append("Expires: ", time);

      const warning = document.createElement("p");
      warning.textContent = "Anyone who sees this invitation link or QR code can attempt to use it while its access rules allow. Share it only where intended viewers can see it.";
      this.#result.append(label, expiry, warning);

      try {
        const qrUrl = await renderInvitationQr(url);
        if (this.#active !== active) return;
        const image = document.createElement("img");
        image.alt = "Guest invitation QR code";
        image.addEventListener("error", () => {
          if (!this.#result.contains(image)) return;
          image.remove();
          this.#status.textContent = qrUnavailable;
        }, { once: true });
        image.src = qrUrl;
        this.#result.prepend(image);
        this.#status.textContent = "Guest invitation created.";
      } catch {
        if (this.#active === active) this.#status.textContent = qrUnavailable;
      }
    } catch (error) {
      if (this.#active === active) {
        this.#status.textContent = error instanceof InvitationFailure ? error.message : "Could not generate an invitation. Check GuestPlayer Ingress.";
      }
    } finally {
      if (this.#active === active) {
        this.#active = undefined;
        this.#updateAvailability();
      }
    }
  }
}

if (!customElements.get("guestplayer-fast-invitation")) {
  customElements.define("guestplayer-fast-invitation", FastInvitationCard);
}
