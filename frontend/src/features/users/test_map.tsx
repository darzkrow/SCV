const usuarios = [{id: "1", roles: [{id: "1", rol: "recepcion"}]}];
const result = usuarios.map((usuario) => (
  <tr key={usuario.id}>
    <td>{usuario.roles.map((rol) => (
      <span key={rol.id}>{rol.rol}</span>
    ))}</td>
  </tr>
));
console.log(result);