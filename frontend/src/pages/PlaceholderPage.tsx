import { CheckCircle2, type LucideIcon } from "lucide-react";

import { Card, CardBody } from "../components/ui/Card";
import { PageHeader } from "../components/ui/PageHeader";

export default function PlaceholderPage({
  eyebrow,
  title,
  description,
  icon: Icon,
  stage,
  features,
}: {
  eyebrow?: string;
  title: string;
  description: string;
  icon: LucideIcon;
  stage: string;
  features: string[];
}) {
  return (
    <div className="space-y-6">
      <PageHeader eyebrow={eyebrow} title={title} description={description} />
      <Card>
        <CardBody className="px-6 py-10 sm:px-10">
          <div className="mx-auto max-w-xl">
            <span className="flex size-11 items-center justify-center rounded-xl border border-line bg-panel text-accent-strong">
              <Icon className="size-5" aria-hidden />
            </span>
            <p className="mt-5 text-[11.5px] font-medium text-muted">
              {stage}
            </p>
            <h2 className="mt-1 text-lg font-semibold tracking-tight text-ink">
              This module is being connected to the live API
            </h2>
            <p className="mt-2 text-sm leading-6 text-muted">
              The backend endpoints are already available. The interface for this
              workspace is part of the current Phase 5 build and will use these real
              operations:
            </p>
            <ul className="mt-5 space-y-2.5">
              {features.map((feature) => (
                <li key={feature} className="flex items-start gap-2.5 text-sm text-ink">
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-positive" aria-hidden />
                  {feature}
                </li>
              ))}
            </ul>
          </div>
        </CardBody>
      </Card>
    </div>
  );
}
