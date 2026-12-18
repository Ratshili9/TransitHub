import {
  CheckCircle2,
  Clock,
  EyeOff,
  Info,
  MapPin,
  MapPinned,
  Radio,
  Sparkles,
  TriangleAlert,
} from "lucide-react";
import { Badge, Button } from "../../components/ui";
import type { AdminOperatorSummary, Region, RegionStatus } from "../../lib/types";
import {
  countLabel,
  nextRegions,
  regionCounts,
  sortRegions,
} from "./adminMeta";
import { AdminDemoNote } from "./adminUi";

export interface AdminRegionsProps {
  regions: Region[];
  operators: AdminOperatorSummary[];
  onToggle: (region: Region, next: RegionStatus) => void;
}

/**
 * Regions: rollout control for all 9 provinces. Counts are derived from the
 * admin operators list; toggling is confirmed in a dialog (see Workspace).
 */
export default function AdminRegions({ regions, operators, onToggle }: AdminRegionsProps) {
  const ordered = sortRegions(regions);
  const liveRegions = ordered.filter((region) => region.status === "live");
  const upcoming = ordered.length - liveRegions.length;
  const next = nextRegions(ordered, 3);

  return (
    <div className="admin-view admin-regions">
      <div className="admin-toolbar admin-toolbar--intro">
        <p className="admin-intro">
          Control where TransitHub is live. Operators only appear to riders in live provinces. Launch plan: Limpopo
          first, then Gauteng, Western Cape, KwaZulu-Natal and the rest.
        </p>
      </div>

      <section className="admin-regionsum" aria-label="Rollout summary">
        <div className="admin-regionsum__main">
          <span className="admin-regionsum__eyebrow">
            <MapPinned size={14} aria-hidden="true" /> Rollout status
          </span>
          <div className="admin-regionsum__count">
            <span className="admin-regionsum__num">{liveRegions.length}</span>
            <span className="admin-regionsum__of">of {ordered.length} provinces live</span>
          </div>
        </div>
        <div className="admin-regionsum__barwrap">
          <div
            className="admin-rollout__bar admin-rollout__bar--lg"
            role="img"
            aria-label={`${liveRegions.length} of ${ordered.length} provinces are live`}
          >
            {ordered.map((region) => (
              <span
                key={region.id}
                className={`admin-rollout__seg ${region.status === "live" ? "is-live" : ""}`.trim()}
              />
            ))}
          </div>
          <div className="admin-rollout__legend">
            <span>
              <i className="admin-rollout__lg-dot is-live" aria-hidden="true" /> Live now
            </span>
            <span>
              <i className="admin-rollout__lg-dot" aria-hidden="true" /> Coming soon
            </span>
          </div>
        </div>
        <div className="admin-regionsum__next">
          <span className="admin-regionsum__nextlabel">Next up</span>
          <p>
            {next.length > 0 ? (
              <>
                {next.map((region) => region.name).join(" → ")}
                {upcoming > next.length ? `, then ${upcoming - next.length} more` : ""}
              </>
            ) : (
              "Every province is live."
            )}
          </p>
        </div>
      </section>

      <ul className="admin-regiongrid">
        {ordered.map((region, index) => {
          const live = region.status === "live";
          const counts = regionCounts(region.name, operators);
          const isLaunch = region.name === "Limpopo";
          return (
            <li key={region.id}>
              <article
                className={`admin-region ${live ? "is-live" : ""}`.trim()}
                aria-labelledby={`region-${region.id}-name`}
              >
                <div className="admin-region__top">
                  <span className="admin-region__num" aria-hidden="true">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <div className="admin-region__badges">
                    {isLaunch && live && (
                      <span className="admin-flag admin-flag--brand">
                        <Sparkles size={12} aria-hidden="true" /> Launch region
                      </span>
                    )}
                    {live ? (
                      <Badge tone="green" dot>
                        Live now
                      </Badge>
                    ) : (
                      <Badge tone="neutral" icon={<Clock aria-hidden="true" />}>
                        Coming soon
                      </Badge>
                    )}
                  </div>
                </div>

                <h2 className="admin-region__name" id={`region-${region.id}-name`}>
                  {region.name}
                </h2>
                <p className="admin-region__note">
                  {live
                    ? "Riders here can browse routes, see live buses and buy passes."
                    : "Not visible to riders yet. Switch it live when you're ready to launch."}
                </p>

                <dl className="admin-region__stats">
                  <div>
                    <dt>Operators</dt>
                    <dd>{counts.operators}</dd>
                  </div>
                  <div>
                    <dt>Routes</dt>
                    <dd>{counts.routes}</dd>
                  </div>
                </dl>

                {live && counts.activeOperators > 0 && (
                  <p className="admin-region__hintline admin-region__hintline--ok">
                    <CheckCircle2 size={14} aria-hidden="true" />
                    {countLabel(counts.activeOperators, "active operator")} visible to riders
                    {counts.operators > counts.activeOperators
                      ? ` · ${counts.operators - counts.activeOperators} suspended`
                      : ""}
                    .
                  </p>
                )}
                {live && counts.activeOperators === 0 && (
                  <p className="admin-region__hintline admin-region__hintline--warn">
                    <TriangleAlert size={14} aria-hidden="true" />
                    No active operators — riders see an empty network until you onboard one.
                  </p>
                )}
                {!live && counts.operators > 0 && (
                  <p className="admin-region__hintline admin-region__hintline--warn">
                    <EyeOff size={14} aria-hidden="true" />
                    {countLabel(counts.operators, "operator")} waiting — hidden from riders until this province goes
                    live.
                  </p>
                )}
                {!live && counts.operators === 0 && (
                  <p className="admin-region__hintline">
                    <Info size={14} aria-hidden="true" />
                    No operators in {region.name} yet.
                  </p>
                )}

                <Button
                  variant={live ? "secondary" : "primary"}
                  full
                  icon={live ? <EyeOff size={15} aria-hidden="true" /> : <Radio size={15} aria-hidden="true" />}
                  onClick={() => onToggle(region, live ? "coming_soon" : "live")}
                  aria-label={live ? `Set ${region.name} to coming soon` : `Make ${region.name} live`}
                >
                  {live ? "Set coming soon" : "Make live"}
                </Button>
              </article>
            </li>
          );
        })}
      </ul>

      <div className="admin-regions__footnote">
        <p>
          <MapPin size={14} aria-hidden="true" />
          <span>
            Operators in a coming-soon province stay active and can sign in — they just don&apos;t appear to riders
            until the province is live. Limpopo is the launch region: keep it live for demos.
          </span>
        </p>
      </div>

      <AdminDemoNote>
        Launch order and province names follow the regional rollout plan. Live changes reach the passenger Home
        coverage strip as soon as its next refresh runs. Demo data — no real provincial agreements exist.
      </AdminDemoNote>
    </div>
  );
}
