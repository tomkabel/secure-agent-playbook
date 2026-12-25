class OrdersController < ApplicationController
  skip_before_action :verify_authenticity_token

  def show
    @order = Order.find(params[:id])
  end

  def index
    @orders = Order.where("status = '#{params[:status]}'")
  end

  def update
    Order.find(params[:id]).update(params.require(:order).permit!)
    redirect_to params[:return_to]
  end
end
