/** Local protocol envelope builder. Transport and authentication belong to the embedding app. */
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
export type Envelope = { version: "0.1"; id: string; operation: string; payload: Record<string, Json> };
export function envelope(id: string, operation: string, payload: Record<string, Json>): Envelope {
  if (!id || id.length > 256 || !operation || operation.length > 256) throw new Error("Invalid envelope");
  return { version: "0.1", id, operation, payload };
}
export type Result = { version: "0.1"; id: string; result: Record<string, Json> };
