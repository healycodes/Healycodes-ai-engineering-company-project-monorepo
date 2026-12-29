// jsdom (the browser stand-in Jest uses) has no TextEncoder; Node's is the same API.
import { TextDecoder, TextEncoder } from "util";

Object.assign(globalThis, { TextEncoder, TextDecoder });
