import type { RouteDefinition } from "@solidjs/router";
import Accounts from "./pages/Accounts";
import Twint from "./modules/twint/Twint";
import TwintPayouts from "./modules/twint/Payouts";
import AdminData from "./pages/AdminData";
import AdminModules from "./pages/AdminModules";
import AdminSettings from "./pages/AdminSettings";
import AdminUsers from "./pages/AdminUsers";
import Book from "./pages/Book";
import Close from "./pages/Close";
import Dashboard from "./pages/Dashboard";
import Finance from "./pages/Finance";
import Forgot from "./pages/Forgot";
import Help from "./pages/Help";
import Invite from "./pages/Invite";
import Journal from "./pages/Journal";
import Me from "./pages/Me";
import MemberEdit from "./pages/MemberEdit";
import Members from "./pages/Members";
import Password from "./pages/Password";
import Projects from "./pages/Projects";
import Reports from "./pages/Reports";
import Resign from "./pages/Resign";
import Txn from "./pages/Txn";
// pages of the optional modules (src/modules/<key>/)
import AddressBooks from "./modules/addressbooks/AddressBooks";
import DavServer from "./modules/addressbooks/DavServer";
import Apply from "./modules/applications/Apply";
import Assemblies from "./modules/assembly/Assemblies";
import Assembly from "./modules/assembly/Assembly";
import { BankPreview, BankUpload } from "./modules/bank/Bank";
import Budget from "./modules/budget/Budget";
import Dates from "./modules/groups/Dates";
import Group from "./modules/groups/Group";
import Groups from "./modules/groups/Groups";
import Meeting from "./modules/groups/Meeting";
import Invoice from "./modules/invoices/Invoice";
import Invoices from "./modules/invoices/Invoices";
import Claim from "./modules/expenses/Claim";
import Household from "./modules/households/Household";
import Households from "./modules/households/Households";
import Inventory from "./modules/inventory/Inventory";
import Document from "./modules/documents/Document";
import Documents from "./modules/documents/Documents";
import Item from "./modules/inventory/Item";
import Claims from "./modules/expenses/Claims";
import Donations from "./modules/donations/Donations";
import Donor from "./modules/donations/Donor";
import Donors from "./modules/donations/Donors";
import Supporters from "./modules/donations/Supporters";
import Expenses from "./modules/expenses/Expenses";
import EventPage from "./modules/events/Event";
import Events from "./modules/events/Events";
import PublicEvent, { PublicEvents } from "./modules/events/PublicEvent";
import Circular from "./modules/mail/Circular";
import Reminders from "./modules/reminders/Reminders";
import Tokens from "./modules/tokens/Tokens";
import OidcCallback from "./modules/oidc/Callback";
import OidcSettings from "./modules/oidc/Settings";
import Employment from "./modules/employment/Employment";
import Employments, { NewEmployment } from "./modules/employment/Employments";
import Payslip, { Draft } from "./modules/employment/Payslip";
import EmploymentRun from "./modules/employment/Run";
import EmploymentSettings from "./modules/employment/Settings";
import EmploymentYear from "./modules/employment/Year";
import { gate } from "./components/ModuleGate";
import { modulePage } from "./components/ModuleSlots";
import { externalModules, moduleRoutes } from "./moduleRegistry";

/** Every page of the app; pages of optional modules are wrapped in `gate(module, Page)`. The server knows none of these paths: Caddy (and Vite) answer index.html. */
export const routes: RouteDefinition[] = [
  { path: "/", component: Dashboard },
  { path: "/login", component: Dashboard },
  { path: "/login/oidc", component: gate("oidc", OidcCallback) },
  { path: "/invite/:token", component: Invite },
  { path: "/forgot", component: Forgot },
  { path: "/apply", component: Apply },
  { path: "/signup", component: gate("events", PublicEvents) },
  { path: "/signup/:id", component: gate("events", PublicEvent) },
  { path: "/me", component: Me },
  { path: "/me/password", component: Password },
  { path: "/me/resign", component: Resign },
  { path: "/groups", component: gate("groups", Groups) },
  { path: "/groups/:key", component: gate("groups", Group) },
  { path: "/groups/:key/meetings/:id", component: gate("groups", Meeting) },
  { path: "/dates", component: gate("groups", Dates) },
  { path: "/events", component: gate("events", Events) },
  { path: "/events/:id", component: gate("events", EventPage) },
  { path: "/address-books", component: gate("addressbooks", AddressBooks) },
  { path: "/members", component: Members },
  { path: "/members/new", component: MemberEdit },
  { path: "/members/mail", component: gate("mail", Circular) },
  { path: "/members/:id", component: MemberEdit },
  { path: "/households", component: gate("households", Households) },
  { path: "/households/:id", component: gate("households", Household) },
  { path: "/inventory", component: gate("inventory", Inventory) },
  { path: "/inventory/:id", component: gate("inventory", Item) },
  { path: "/documents", component: gate("documents", Documents) },
  { path: "/documents/:id", component: gate("documents", Document) },
  { path: "/finance", component: Finance },
  { path: "/finance/journal", component: Journal },
  { path: "/finance/txn/:id", component: Txn },
  { path: "/finance/book", component: Book },
  { path: "/finance/accounts", component: Accounts },
  { path: "/finance/projects", component: Projects },
  { path: "/finance/close", component: Close },
  { path: "/finance/budget", component: gate("budget", Budget) },
  { path: "/expenses", component: gate("expenses", Expenses) },
  { path: "/assembly", component: gate("assembly", Assemblies) },
  { path: "/assembly/:id", component: gate("assembly", Assembly) },
  { path: "/finance/expenses", component: gate("expenses", Claims) },
  { path: "/finance/expenses/:id", component: gate("expenses", Claim) },
  { path: "/donations", component: gate("donations", Donations) },
  { path: "/donations/donors", component: gate("donations", Donors) },
  { path: "/donations/donors/:id", component: gate("donations", Donor) },
  { path: "/donations/supporters", component: gate("donations", Supporters) },
  { path: "/employment", component: gate("employment", Employments) },
  { path: "/employment/new", component: gate("employment", NewEmployment) },
  { path: "/employment/run", component: gate("employment", EmploymentRun) },
  { path: "/employment/settings", component: gate("employment", EmploymentSettings) },
  { path: "/employment/year/:year", component: gate("employment", EmploymentYear) },
  { path: "/employment/drafts/:id", component: gate("employment", Draft) },
  { path: "/employment/payslips/:number", component: gate("employment", Payslip) },
  { path: "/employment/:id", component: gate("employment", Employment) },
  { path: "/finance/bank", component: gate("bank", BankUpload) },
  { path: "/twint", component: gate("twint", Twint) },
  { path: "/finance/twint", component: gate("twint", TwintPayouts) },
  { path: "/finance/bank/:token", component: gate("bank", BankPreview) },
  { path: "/invoices", component: gate("invoices", Invoices) },
  { path: "/invoices/reminders", component: gate("reminders", Reminders) },
  { path: "/invoices/:number", component: gate("invoices", Invoice) },
  { path: "/reports", component: Reports },
  { path: "/tokens", component: gate("tokens", Tokens) },
  { path: "/admin/users", component: AdminUsers },
  { path: "/admin/settings", component: AdminSettings },
  { path: "/admin/modules", component: AdminModules },
  { path: "/admin/dav", component: gate("addressbooks", DavServer) },
  { path: "/admin/oidc", component: gate("oidc", OidcSettings) },
  { path: "/admin/data", component: AdminData },
  { path: "/help", component: Help },
  // the external modules' pages (src/modules/external/<key>/), behind their gate and error boundary
  ...moduleRoutes(externalModules(), modulePage),
];
