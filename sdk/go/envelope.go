// Package upaps models the local draft request and response envelopes.
package upaps

import "errors"

type Envelope struct {
	Version string         `json:"version"`
	ID string              `json:"id"`
	Operation string       `json:"operation"`
	Payload map[string]any `json:"payload"`
}
type Result struct {
	Version string `json:"version"`
	ID string `json:"id"`
	Result map[string]any `json:"result"`
}
func NewEnvelope(id, operation string, payload map[string]any) (Envelope, error) {
	if len(id) == 0 || len(id) > 256 || len(operation) == 0 || len(operation) > 256 || payload == nil {
		return Envelope{}, errors.New("invalid envelope")
	}
	return Envelope{"0.1", id, operation, payload}, nil
}
