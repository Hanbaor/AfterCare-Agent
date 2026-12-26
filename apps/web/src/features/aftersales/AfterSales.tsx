import type { Api, Contact, Me } from "../../lib/types";
import { ReturnDetail } from "./ReturnDetail";
import { ReturnRequest } from "./ReturnRequest";
import { SalesList } from "./SalesList";
import { QuickVisionInspect } from "../support/VisionInspectCard";

export function AfterSales({
  api,
  me,
  contact,
}: {
  api: Api;
  me: Me;
  contact: Contact;
}) {
  const params = new URLSearchParams(location.search),
    item = params.get("apply"),
    claim = params.get("application");
  if (item)
    return (
      <ReturnRequest key={item} api={api} me={me} item={item} contact={contact} />
    );
  if (claim)
    return <ReturnDetail key={claim} api={api} claim={claim} contact={contact} mall={me.shop === "mall"} />;
  return (
    <>
      <SalesList api={api} />
      {me.shop === "mall" && (
        <div className="page-container pb-16">
          <div className="mx-auto max-w-4xl">
            <QuickVisionInspect api={api} />
          </div>
        </div>
      )}
    </>
  );
}
