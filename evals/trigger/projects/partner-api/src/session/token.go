package session

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"os"
	"strings"
)

func Sign(userID string) string {
	mac := hmac.New(sha256.New, []byte(os.Getenv("TOKEN_KEY")))
	mac.Write([]byte(userID))
	return userID + "." + base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
}

func Verify(token string) (string, bool) {
	parts := strings.SplitN(token, ".", 2)
	if len(parts) != 2 {
		return "", false
	}
	return parts[0], strings.HasPrefix(Sign(parts[0]), parts[0]+"."+parts[1])
}
