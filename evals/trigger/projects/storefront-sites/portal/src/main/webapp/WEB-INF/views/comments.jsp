<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>
<h1>Comments for ${param.topic}</h1>
<c:forEach items="${comments}" var="comment">
  <div><b>${comment.author}</b>: ${comment.body}</div>
</c:forEach>
<form method="post" action="/comments">
  <input name="author"><textarea name="body"></textarea><button>Post</button>
</form>
