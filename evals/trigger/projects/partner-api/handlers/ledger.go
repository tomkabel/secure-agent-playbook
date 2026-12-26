package handlers

import (
	"context"

	pb "example.com/partner/proto"
)

type Server struct{ Store Store }

func (s *Server) GetAccount(ctx context.Context, r *pb.AccountRequest) (*pb.Account, error) {
	return s.Store.Account(ctx, r.Id)
}

func (s *Server) Transfer(ctx context.Context, r *pb.TransferRequest) (*pb.Account, error) {
	return s.Store.Move(ctx, r.From, r.To, r.Amount)
}
