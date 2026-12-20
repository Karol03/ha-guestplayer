import { ADDON_SLUG } from "@guestplayer/shared/ingress";
import { createRoot } from "react-dom/client";
import type { Root } from "react-dom/client";
import playerCss from "../styles/player.css?inline";
import cardCss from "./card.css?inline";
import { DashboardPlayer } from "./DashboardPlayer";
import type { Hass } from "./DashboardPlayer";

const TAG = "guestplayer-player-card";

/** The add-on that installed the card puts its own slug in the script's address. */
export function installedSlug(scriptUrl: string): string | undefined {
  const slug = new URL(scriptUrl).searchParams.get("addon");
  return slug && ADDON_SLUG.test(slug) ? slug : undefined;
}
const defaultSlug = installedSlug(import.meta.url);

export class PlayerCard extends HTMLElement {
  #hass?: Hass;
  #slug?: string;
  #root?: Root;
  #frame = document.createElement("div");

  constructor() {
    super();
    const style = document.createElement("style");
    style.textContent = `${playerCss}\n${cardCss}`;
    const card = document.createElement("ha-card");
    this.#frame.className = "frame";
    card.append(this.#frame);
    this.attachShadow({ mode: "open" }).append(style, card);
  }

  setConfig(config: { addon_slug?: unknown }): void {
    const slug = config?.addon_slug ?? defaultSlug;
    if (typeof slug !== "string" || !ADDON_SLUG.test(slug)) {
      throw new Error("Set addon_slug to the installed GuestPlayer add-on's full slug.");
    }
    this.#slug = slug;
    this.#render();
  }

  set hass(hass: Hass) {
    const previous = this.#hass;
    this.#hass = hass;
    // Home Assistant sets this for every change in the house; the card needs only its connection and user.
    if (previous?.connected === hass.connected && previous.user?.id === hass.user?.id
      && previous.locale === hass.locale && previous.language === hass.language) return;
    this.#render();
  }

  connectedCallback(): void {
    this.#root ??= createRoot(this.#frame);
    this.#render();
  }

  disconnectedCallback(): void {
    this.#root?.unmount();
    this.#root = undefined;
  }

  getCardSize(): number { return 12; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  static getConfigForm() {
    return { schema: [{ name: "addon_slug", required: !defaultSlug, selector: { text: {} } }] };
  }

  // The add-on's sidebar panel is named after its full slug.
  static getStubConfig(hass: Hass) {
    if (defaultSlug) return {};
    const slug = Object.keys(hass.panels ?? {}).find(name => /(^|_)guestplayer$/.test(name));
    return { addon_slug: slug ?? "local_guestplayer" };
  }

  #render(): void {
    if (!this.#root || !this.#hass || !this.#slug) return;
    this.#root.render(<DashboardPlayer key={this.#slug} hass={this.#hass} slug={this.#slug} />);
  }
}

if (!customElements.get(TAG)) {
  customElements.define(TAG, PlayerCard);
  const registry = window as unknown as { customCards?: object[] };
  (registry.customCards ??= []).push({
    type: TAG, name: "GuestPlayer", description: "GuestPlayer's player, search and queue",
  });
}
