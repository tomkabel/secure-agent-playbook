package chat

import "net/http"

// Register mounts the chat routes. The WebSocket handler is not written yet.
func Register(mux *http.ServeMux, hub *Hub) {
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(200) })
}
