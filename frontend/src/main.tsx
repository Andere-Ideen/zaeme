import { render } from "@solidjs/web";
import { createRouter } from "@solidjs/router";
import "./styles/app.css";
import Layout, { NotFound } from "./components/Layout";
import { loadSession } from "./session";
import { routes } from "./routes";

const Router = createRouter({ routes: [...routes, { path: "*404", component: NotFound }] });

loadSession().catch(() => {}); // the layout shows sessionError

render(() => <Router>{(props) => <Layout>{props.children}</Layout>}</Router>, document.getElementById("app")!);
