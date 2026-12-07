import { lookup } from "./service";
export function View() {
    return <span>{lookup("Ada")}</span>;
}
