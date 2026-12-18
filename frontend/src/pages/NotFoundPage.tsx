import { ArrowLeft, Compass } from "lucide-react";
import { Link } from "react-router-dom";

import { EmptyState } from "../components/ui/States";

export default function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="w-full max-w-lg rounded-xl border border-line bg-surface shadow-card">
        <EmptyState
          icon={Compass}
          title="Page not found"
          description="That route does not exist in the AVENIQ workspace. Use the navigation to return to a live module."
          action={
            <Link
              to="/"
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-accent px-4 text-sm font-medium text-white hover:bg-accent-strong"
            >
              <ArrowLeft className="size-4" aria-hidden />
              Back to overview
            </Link>
          }
        />
      </div>
    </div>
  );
}
