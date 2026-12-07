import express from "express";
import { lookup } from "./service";

const app = express();
app.use(auth);
app.get("/users", auth, lookup);
cache.get("unrelated", lookup);
app.get(dynamicPath, lookup);
export { lookup as findUser };
