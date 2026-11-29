import { getAppSearch } from "../../lib/sandbox";
import type { Api, Contact, Me } from "../../lib/types";
import { ReturnDetail } from "./ReturnDetail";
import { ReturnRequest } from "./ReturnRequest";
import { SalesList } from "./SalesList";

export function AfterSales({
  api,
  me,
  contact,
}: {
  api: Api;
  me: Me;
  contact: Contact;
}) {
  const params = new URLSearchParams(getAppSearch()),
    item = params.get("apply"),
    claim = params.get("application");
  if (item)
    return (
      <ReturnRequest key={item} api={api} me={me} item={item} contact={contact} />
    );
  if (claim)
    return <ReturnDetail key={claim} api={api} claim={claim} contact={contact} />;
  return <SalesList api={api} />;
}
